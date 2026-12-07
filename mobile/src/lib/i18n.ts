// Minimal English / Hindi labels for the main UI (full Hindi chatbot is future scope).
import { useAuth } from './auth';

const HI: Record<string, string> = {
  Dashboard: 'डैशबोर्ड', 'Find Land': 'ज़मीन खोजें', 'AI Planner': 'AI योजना', Deals: 'सौदे', Profile: 'प्रोफ़ाइल',
  'My Lands': 'मेरी ज़मीन', Requests: 'अनुरोध', Agreements: 'समझौते', 'Recommended crop': 'सुझाई गई फ़सल',
  'Expected production': 'अनुमानित उपज', 'Net profit': 'शुद्ध लाभ', Revenue: 'आय', Cost: 'लागत',
  Fertilizer: 'खाद', 'Owner provides': 'मालिक देगा', 'Farmer provides': 'किसान देगा', Farmer: 'किसान',
  Owner: 'मालिक', Land: 'ज़मीन', Season: 'मौसम', Logout: 'लॉग आउट', Login: 'लॉग इन', Register: 'रजिस्टर',
  'Profit sharing': 'लाभ बंटवारा', Weather: 'मौसम', Notifications: 'सूचनाएँ', 'Request lease': 'पट्टा अनुरोध',
  'Get AI farm plan': 'AI खेती योजना देखें', Suitability: 'उपयुक्तता', Warnings: 'चेतावनी', Language: 'भाषा',
};

export function useT() {
  const { user } = useAuth();
  return (s: string) => (user?.language === 'hi' ? HI[s] || s : s);
}
