import { createBrowserRouter, Link } from 'react-router-dom';
import { Compass } from 'lucide-react';
import { ProtectedRoute } from './layout/ProtectedRoute';
import { AppLayout } from './layout/AppLayout';
import { AuthLayout } from './layout/AuthLayout';
import { LoginPage } from '@/features/auth/components/LoginPage';
import { RegisterPage } from '@/features/auth/components/RegisterPage';
import { DashboardPage } from '@/features/dashboard/components/DashboardPage';
import { ProjectListPage } from '@/features/projects/components/ProjectListPage';
import { ProjectDetailPage } from '@/features/projects/components/ProjectDetailPage';
import { UploadPage } from '@/features/datasets/components/UploadPage';
import { DatasetUnderstandingPage } from '@/features/datasets/components/DatasetUnderstandingPage';
import { AnalysisPage } from '@/features/analysis/components';
import { ReportPage } from '@/features/report/components/ReportPage';
import { PowerBIPage } from '@/features/powerbi/components/PowerBIPage';
import { SettingsPage } from '@/features/settings/components/SettingsPage';
import { EmptyState } from '@/components/ui/EmptyState';
import { Button } from '@/components/ui/Button';

const NotFound = (
  <EmptyState
    icon={Compass}
    title="Page not found"
    description="That page does not exist. Use the sidebar to get back to your projects."
    action={<Link to="/"><Button>Go to Dashboard</Button></Link>}
  />
);

export const router = createBrowserRouter([
  {
    element: <AuthLayout />,
    children: [
      { path: '/login', element: <LoginPage /> },
      { path: '/register', element: <RegisterPage /> },
    ],
  },
  {
    element: (
      <ProtectedRoute>
        <AppLayout />
      </ProtectedRoute>
    ),
    children: [
      { path: '/', element: <DashboardPage /> },
      { path: '/projects', element: <ProjectListPage /> },
      {
        path: '/projects/:projectId',
        element: <ProjectDetailPage />,
        children: [
          { index: true, element: <UploadPage /> },
          { path: 'upload', element: <UploadPage /> },
          { path: 'dataset', element: <DatasetUnderstandingPage /> },
          { path: 'analysis', element: <AnalysisPage /> },
          { path: 'report', element: <ReportPage /> },
        ]
      },
      { path: '/powerbi', element: <PowerBIPage /> },
      { path: '/settings', element: <SettingsPage /> },
      { path: '*', element: NotFound },
    ],
  },
]);
