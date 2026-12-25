// assets
import { IconDashboard, IconScript, IconClock, IconKey, IconFileText, IconHistory, IconSettings } from '@tabler/icons-react';

// constant
const icons = { IconDashboard, IconScript, IconClock, IconKey, IconFileText, IconHistory, IconSettings };

// ==============================|| DESTO MENU ITEMS ||============================== //

const dashboard = {
  id: 'desto',
  type: 'group',
  children: [
    {
      id: 'dashboard',
      title: 'Dashboard',
      type: 'item',
      url: '/',
      icon: icons.IconDashboard,
      breadcrumbs: false
    },
    {
      id: 'scripts',
      title: 'Scripts',
      type: 'item',
      url: '/scripts',
      icon: icons.IconScript,
      breadcrumbs: false
    },
    {
      id: 'schedules',
      title: 'Agendamentos',
      type: 'item',
      url: '/schedules',
      icon: icons.IconClock,
      breadcrumbs: false
    },
    {
      id: 'secrets',
      title: 'Secrets',
      type: 'item',
      url: '/secrets',
      icon: icons.IconKey,
      breadcrumbs: false
    },
    {
      id: 'logs',
      title: 'Logs',
      type: 'item',
      url: '/logs',
      icon: icons.IconFileText,
      breadcrumbs: false
    },
    {
      id: 'history',
      title: 'Histórico',
      type: 'item',
      url: '/history',
      icon: icons.IconHistory,
      breadcrumbs: false
    },
    {
      id: 'settings',
      title: 'Configurações',
      type: 'item',
      url: '/settings',
      icon: icons.IconSettings,
      breadcrumbs: false
    }
  ]
};

export default dashboard;
