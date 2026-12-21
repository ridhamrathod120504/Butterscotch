# Frontend - AI Lead Generation SaaS

Next.js 15 application with React 19, TypeScript, Tailwind CSS, and shadcn/ui.

## Tech Stack

- **Next.js 15**: React framework with App Router
- **React 19**: Latest React with server components
- **TypeScript**: Type-safe development
- **Tailwind CSS 4**: Utility-first styling
- **shadcn/ui**: Beautiful, accessible UI components
- **Zustand**: State management (to be added)
- **TanStack Query**: Data fetching (to be added)
- **Socket.io Client**: Real-time updates (to be added)

## Getting Started

### Install Dependencies

```bash
npm install
```

### Development Server

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

### Build for Production

```bash
npm run build
npm start
```

### Environment Variables

Create a `.env.local` file:

```bash
# API
NEXT_PUBLIC_API_URL=http://localhost:8000

# Supabase
NEXT_PUBLIC_SUPABASE_URL=your_supabase_url
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_supabase_anon_key
```

## Project Structure

```
frontend/
├── app/                    # Next.js App Router
│   ├── (auth)/            # Authentication pages
│   ├── (dashboard)/       # Dashboard pages
│   ├── layout.tsx         # Root layout
│   └── page.tsx           # Home page
│
├── components/            # React components
│   ├── ui/               # shadcn/ui components
│   ├── dashboard/        # Dashboard components
│   ├── businesses/       # Business components
│   └── leads/            # Lead components
│
├── lib/                  # Utilities
│   └── utils.ts         # Helper functions
│
├── public/              # Static assets
└── package.json
```

## Available Scripts

- `npm run dev` - Start development server
- `npm run build` - Build for production
- `npm start` - Start production server
- `npm run lint` - Run ESLint

## Adding shadcn/ui Components

The project is configured for shadcn/ui. Add components:

```bash
npx shadcn@latest add button
npx shadcn@latest add input
npx shadcn@latest add card
# etc.
```

## Learn More

- [Next.js Documentation](https://nextjs.org/docs)
- [React Documentation](https://react.dev)
- [Tailwind CSS](https://tailwindcss.com)
- [shadcn/ui](https://ui.shadcn.com)
