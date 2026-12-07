import { RoleTabs } from '@/components/RoleTabs';

export default function FarmerLayout() {
  return (
    <RoleTabs tabs={[
      { name: 'index', title: 'Dashboard', icon: 'home-outline' },
      { name: 'lands', title: 'Find Land', icon: 'search-outline' },
      { name: 'planner', title: 'AI Planner', icon: 'sparkles-outline' },
      { name: 'deals', title: 'Deals', icon: 'document-text-outline' },
      { name: 'profile', title: 'Profile', icon: 'person-outline' },
    ]} />
  );
}
