"""
WebSocket/Socket.IO handlers for real-time updates.
"""
import logging
from typing import Dict, Any
from jose import ExpiredSignatureError, JWTError
import socketio

from app.config import settings
from app.auth.utils import verify_token

logger = logging.getLogger(__name__)

# Create Socket.IO instance
sio = socketio.AsyncServer(
    cors_allowed_origins=["http://localhost:3000"],
    async_mode='asgi'
)

socketio_app = socketio.ASGIApp(sio)


async def verify_websocket_token(sid: str, auth: Dict[str, Any]) -> str | None:
    """
    Verify JWT token from WebSocket connection.
    
    Args:
        sid: Socket ID
        auth: Authentication data from client
        
    Returns:
        User email if valid, None otherwise
    """
    token = auth.get('token')
    if not token:
        logger.warning(f"WebSocket connection {sid} rejected: No token provided")
        return None
    
    try:
        email = verify_token(token)
        logger.info(f"WebSocket connection {sid} authenticated for user: {email}")
        return email
    except ExpiredSignatureError:
        logger.warning(f"WebSocket connection {sid} rejected: Token expired")
        return None
    except JWTError as e:
        logger.warning(f"WebSocket connection {sid} rejected: Invalid token: {e}")
        return None


@sio.event
async def connect(sid: str, environ: Dict[str, Any], auth: Dict[str, Any]):
    """
    Handle WebSocket connection.
    Verifies JWT token and stores user email in session.
    """
    email = await verify_websocket_token(sid, auth)
    if not email:
        # Reject connection if authentication fails
        return False
    
    # Store user email in session
    await sio.save_session(sid, {'email': email})
    logger.info(f"Client {sid} connected")
    return True


@sio.event
async def disconnect(sid: str):
    """
    Handle WebSocket disconnection.
    """
    session = await sio.get_session(sid)
    email = session.get('email', 'unknown')
    logger.info(f"Client {sid} ({email}) disconnected")


@sio.event
async def join(sid: str, data: Dict[str, Any]):
    """
    Join a room (channel) for receiving updates.
    
    Args:
        sid: Socket ID
        data: Dictionary with 'room' key specifying room name
    """
    room = data.get('room')
    if not room:
        await sio.emit('error', {'message': 'Room name required'}, room=sid)
        return
    
    # Verify user has access (optional - add authorization logic here)
    session = await sio.get_session(sid)
    user_email = session.get('email')
    
    if not user_email:
        await sio.emit('error', {'message': 'Not authenticated'}, room=sid)
        return
    
    # Join room
    await sio.enter_room(sid, room)
    logger.info(f"Client {sid} ({user_email}) joined room: {room}")
    await sio.emit('joined', {'room': room}, room=sid)


@sio.event
async def leave(sid: str, data: Dict[str, Any]):
    """
    Leave a room (channel).
    
    Args:
        sid: Socket ID
        data: Dictionary with 'room' key specifying room name
    """
    room = data.get('room')
    if not room:
        await sio.emit('error', {'message': 'Room name required'}, room=sid)
        return
    
    await sio.leave_room(sid, room)
    session = await sio.get_session(sid)
    user_email = session.get('email', 'unknown')
    logger.info(f"Client {sid} ({user_email}) left room: {room}")


async def emit_to_room(room: str, event: str, data: Any):
    """
    Helper function to emit events to a room.
    
    Args:
        room: Room name (channel)
        event: Event name
        data: Data to send
    """
    await sio.emit(event, data, room=room)
    logger.debug(f"Emitted '{event}' to room '{room}'")
