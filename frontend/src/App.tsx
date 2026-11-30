import { Suspense, lazy } from 'react';
import { Outlet, createBrowserRouter, RouterProvider } from 'react-router-dom';
import { FullPageLoader } from '@/components/chat/FullPageLoader';
import { RouteError } from '@/pages/RouteError';

const ChatHomePage = lazy(() =>
  import('@/pages/ChatHomePage').then((module) => ({ default: module.ChatHomePage })),
);
const ChatConversationPage = lazy(() =>
  import('@/pages/ChatConversationPage').then((module) => ({
    default: module.ChatConversationPage,
  })),
);
const NotFoundPage = lazy(() =>
  import('@/pages/NotFoundPage').then((module) => ({ default: module.NotFoundPage })),
);

function RootShell() {
  return <Outlet />;
}

const router = createBrowserRouter([
  {
    element: <RootShell />,
    errorElement: <RouteError />,
    children: [
      { index: true, element: <ChatHomePage /> },
      { path: 'c/:incidentId', element: <ChatConversationPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]);

export function App() {
  return (
    <Suspense fallback={<FullPageLoader label="Loading your workspace…" />}>
      <RouterProvider router={router} />
    </Suspense>
  );
}
