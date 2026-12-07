import { RoleTabs } from '@/components/RoleTabs';

export default function AdminLayout() {
  return (
    <RoleTabs tabs={[
      { name: 'index', title: 'Dashboard', icon: 'stats-chart-outline' },
      { name: 'users', title: 'Users', icon: 'people-outline' },
      { name: 'lands', title: 'Lands', icon: 'map-outline' },
      { name: 'complaints', title: 'Complaints', icon: 'flag-outline' },
      { name: 'more', title: 'Logs', icon: 'list-outline' },
    ]} />
  );
}
