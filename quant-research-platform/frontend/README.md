# Quant Research Platform - Frontend

Next.js 14 frontend for the Quant Research Platform.

## Tech Stack

- **Next.js 14** - React framework with App Router
- **TypeScript** - Type safety
- **Tailwind CSS** - Utility-first CSS framework
- **React Hook Form** - Form handling
- **Zod** - Schema validation
- **Axios** - HTTP client
- **Zustand** - State management (ready for use)
- **Recharts** - Charts library (ready for use)
- **shadcn/ui** - UI component library (Radix UI primitives)

## Getting Started

### Prerequisites

- Node.js 18+ 
- npm or yarn

### Installation

```bash
cd frontend
npm install
```

### Environment Variables

Create a `.env.local` file in the frontend directory:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Development

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

### Build

```bash
npm run build
npm start
```

## Project Structure

```
frontend/
├── app/                    # Next.js App Router
│   ├── (auth)/            # Auth route group
│   │   ├── login/         # Login page
│   │   └── register/      # Register page
│   ├── layout.tsx         # Root layout with AuthProvider
│   ├── page.tsx           # Home page
│   └── globals.css        # Global styles with Tailwind
├── components/            # React components
│   └── navigation/        # Navigation components
│       └── Navbar.tsx     # Main navigation bar
├── lib/                   # Utility libraries
│   ├── api-client.ts      # Axios instance with auth
│   ├── auth-context.tsx   # Auth context and provider
│   └── utils.ts           # Utility functions (cn helper)
├── types/                 # TypeScript type definitions
│   ├── auth.ts            # Auth types
│   ├── backtest.ts        # Backtest types
│   ├── model.ts           # Model types
│   └── strategy.ts        # Strategy types
├── middleware.ts          # Next.js middleware
└── package.json           # Dependencies
```

## Features

### Authentication

- JWT token-based authentication
- Protected routes (client-side)
- Auth context with `useAuth()` hook
- Auto-redirect on login/logout

### API Client

- Typed API functions matching backend schemas
- Automatic token injection
- Error handling and 401 redirects
- Base URL configuration via env

### Type Safety

- All types mirror backend Pydantic schemas
- Strict TypeScript mode enabled
- Type-safe API client methods

## Usage Examples

### Using Auth Context

```tsx
import { useAuth } from '@/lib/auth-context';

function MyComponent() {
  const { user, isAuthenticated, logout } = useAuth();
  
  if (!isAuthenticated) {
    return <div>Please log in</div>;
  }
  
  return <div>Welcome, {user?.email}</div>;
}
```

### Making API Calls

```tsx
import { apiClient } from '@/lib/api-client';

// Get strategies
const strategies = await apiClient.listStrategies();

// Create a strategy
const newStrategy = await apiClient.createStrategy({
  name: 'My Strategy',
  // ... config
});

// Create a backtest
const backtest = await apiClient.createBacktest({
  strategy_id: strategyId,
  start_date: '2023-01-01',
  end_date: '2023-12-31',
  initial_capital: 100000,
});
```

## Next Steps

- Create strategy management pages
- Build model training interface
- Implement backtest visualization with Recharts
- Add more UI components from shadcn/ui
- Set up Zustand stores for global state
