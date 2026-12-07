// Holds the last farm plan so the (large) result can be shown on its own screen without URL params.
import { FarmPlan } from './types';

let current: { plan: FarmPlan; title: string; landId?: number } | null = null;

export const planStore = {
  set: (plan: FarmPlan, title: string, landId?: number) => { current = { plan, title, landId }; },
  get: () => current,
};

export const CROP_LABEL: Record<string, string> = {
  rice: 'Paddy (Dhaan)', wheat: 'Wheat (Gehun)', maize: 'Maize (Makka)', jowar: 'Jowar', bajra: 'Bajra', ragi: 'Ragi',
  barley: 'Barley (Jau)', arhar: 'Arhar/Tur', moong: 'Moong', urad: 'Urad', gram: 'Chana (Gram)', masoor: 'Masoor',
  soybean: 'Soybean', groundnut: 'Groundnut', mustard: 'Mustard (Sarson)', sesamum: 'Sesame (Til)',
  sunflower: 'Sunflower', cotton: 'Cotton (Kapas)', sugarcane: 'Sugarcane (Ganna)', potato: 'Potato (Aloo)',
  onion: 'Onion (Pyaaz)',
};
export const cropLabel = (c?: string | null) => (c ? CROP_LABEL[c] || c : '-');

export const SOILS = ['alluvial', 'black', 'red', 'laterite', 'sandy', 'loamy', 'clay'] as const;
export const IRRIGATIONS = ['none', 'limited', 'canal', 'borewell', 'drip'] as const;
export const SEASONS = ['kharif', 'rabi', 'zaid'] as const;
export const SHARES = [40, 50, 60, 67, 75] as const;
