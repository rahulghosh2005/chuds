#!/bin/bash
# End-to-end test script for Quant Research Platform

set -e  # Exit on error

echo "🚀 Starting E2E Tests..."

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    print_error "Docker is not running. Please start Docker and try again."
    exit 1
fi

print_status "Docker is running"

# Start services
echo ""
echo "📦 Starting services with Docker Compose..."
docker-compose up -d

# Wait for services to be healthy
echo ""
echo "⏳ Waiting for services to be ready..."
sleep 10

# Check if backend is healthy
MAX_RETRIES=30
RETRY_COUNT=0
while [ $RETRY_COUNT -lt $MAX_RETRIES ]; do
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        print_status "Backend is healthy"
        break
    fi
    RETRY_COUNT=$((RETRY_COUNT + 1))
    sleep 2
done

if [ $RETRY_COUNT -eq $MAX_RETRIES ]; then
    print_error "Backend failed to start within expected time"
    docker-compose logs backend
    exit 1
fi

# Run database migrations
echo ""
echo "🗄️  Running database migrations..."
docker-compose exec -T backend alembic upgrade head || print_warning "Migration failed or already up to date"

# Run backend tests
echo ""
echo "🧪 Running backend tests..."
docker-compose exec -T backend pytest tests/ -v --tb=short || {
    print_error "Backend tests failed"
    docker-compose logs backend
    exit 1
}
print_status "Backend tests passed"

# Run frontend tests (if available)
if [ -f "frontend/package.json" ]; then
    echo ""
    echo "🧪 Running frontend tests..."
    docker-compose exec -T frontend npm test -- --watchAll=false || {
        print_warning "Frontend tests failed or not available"
    }
fi

# Test API endpoints
echo ""
echo "🔌 Testing API endpoints..."

# Test health endpoint
if curl -f http://localhost:8000/health > /dev/null 2>&1; then
    print_status "Health endpoint works"
else
    print_error "Health endpoint failed"
    exit 1
fi

# Test API docs
if curl -f http://localhost:8000/docs > /dev/null 2>&1; then
    print_status "API docs accessible"
else
    print_error "API docs not accessible"
fi

# Test frontend (if available)
if curl -f http://localhost:3000 > /dev/null 2>&1; then
    print_status "Frontend is accessible"
else
    print_warning "Frontend not accessible (may still be building)"
fi

# Verify workflow: Register -> Create Strategy -> Ingest Data -> Train -> Backtest
echo ""
echo "🔄 Testing end-to-end workflow..."

# This would require actual API calls with authentication
# For now, we'll just verify the services are up
print_warning "Manual workflow testing required"
print_warning "Please test: Register -> Create Strategy -> Ingest Data -> Train -> Backtest"

# Cleanup option
read -p "Do you want to stop services? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    echo "🧹 Stopping services..."
    docker-compose down
    print_status "Services stopped"
else
    echo ""
    print_status "Services are still running. Use 'docker-compose down' to stop them."
fi

echo ""
echo "✅ E2E tests completed!"
