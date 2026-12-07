import { RoleTabs } from '@/components/RoleTabs';

export default function OwnerLayout() {
  return (
    <RoleTabs tabs={[
      { name: 'index', title: 'Dashboard', icon: 'home-outline' },
      { name: 'lands', title: 'My Lands', icon: 'map-outline' },
      { name: 'requests', title: 'Requests', icon: 'mail-unread-outline' },
      { name: 'deals', title: 'Agreements', icon: 'document-text-outline' },
      { name: 'profile', title: 'Profile', icon: 'person-outline' },
    ]} />
  );
}
