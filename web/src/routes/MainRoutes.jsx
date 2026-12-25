import { lazy } from 'react';

// project imports
import MainLayout from 'layout/MainLayout';
import Loadable from 'ui-component/Loadable';

const Dashboard = Loadable(lazy(() => import('views/Dashboard')));
const Scripts = Loadable(lazy(() => import('views/Scripts')));
const Schedules = Loadable(lazy(() => import('views/Schedules')));
const Secrets = Loadable(lazy(() => import('views/Secrets')));
const Logs = Loadable(lazy(() => import('views/Logs')));
const History = Loadable(lazy(() => import('views/History')));
const Settings = Loadable(lazy(() => import('views/Settings')));

// ==============================|| MAIN ROUTING ||============================== //

const MainRoutes = {
  path: '/',
  element: <MainLayout />,
  children: [
    { path: '/', element: <Dashboard /> },
    { path: 'scripts', element: <Scripts /> },
    { path: 'schedules', element: <Schedules /> },
    { path: 'secrets', element: <Secrets /> },
    { path: 'logs', element: <Logs /> },
    { path: 'history', element: <History /> },
    { path: 'settings', element: <Settings /> }
  ]
};

export default MainRoutes;
