// Shapes returned by the AgriSetu backend (only the fields the app uses).
export type Role = 'FARMER' | 'LANDOWNER' | 'ADMIN';
export type Season = 'kharif' | 'rabi' | 'zaid';
export type SoilType = 'alluvial' | 'black' | 'red' | 'laterite' | 'sandy' | 'loamy' | 'clay';
export type Irrigation = 'none' | 'limited' | 'canal' | 'borewell' | 'drip';

export interface User {
  id: number;
  name: string;
  email: string;
  phone?: string | null;
  role: Role;
  language: 'en' | 'hi';
  is_active: boolean;
}

export interface Soil {
  ph?: number | null;
  nitrogen?: number | null;
  phosphorus?: number | null;
  potassium?: number | null;
  organic_carbon?: number | null;
  source?: string;
}

export interface Land {
  id: number;
  owner_id: number;
  owner_name?: string;
  title: string;
  description?: string | null;
  state: string;
  district?: string | null;
  village?: string | null;
  lat?: number | null;
  lng?: number | null;
  location_is_approximate: boolean;
  distance_km?: number | null;
  area_acres: number;
  soil_type: SoilType;
  irrigation: Irrigation;
  expected_rent_per_acre_year?: number | null;
  preferred_farmer_share?: number | null;
  lease_type: string;
  status: string;
  soil?: Soil | null;
  images: string[];
}

export interface Scenario {
  farmer_share_pct: number;
  owner_share_pct: number;
  template: string;
  responsibility_allocation: { owner: string[]; farmer: string[] };
  cost_allocation: Record<string, { owner_rs: number; farmer_rs: number }>;
  owner_expenses_rs: number;
  farmer_expenses_rs: number;
  produce_share_mode: {
    owner_gross_income_rs: number; farmer_gross_income_rs: number;
    owner_net_rs: number; farmer_net_rs: number; owner_net_after_land_value_rs: number;
  };
  profit_share_mode: {
    net_distributable_profit_rs: number; owner_final_settlement_rs: number; farmer_final_settlement_rs: number;
    owner_profit_share_rs: number; farmer_profit_share_rs: number;
  };
  bad_year?: { produce_share_mode: { owner_net_rs: number; farmer_net_rs: number } };
}

export interface FarmPlan {
  crop_recommendation: {
    recommended_crop: string; hindi_name: string; season: string; duration_days: number;
    confidence: number | null; confidence_note: string; suitability_score: number;
    grown_locally_area_share_pct: number;
    chosen_by_user?: boolean;
    opportunities?: { crop: string; local_area_share_pct: number; net_profit_rs: number; note: string }[];
    alternatives: { crop: string; hindi_name: string; suitability_score: number; expected_yield_q_per_acre: number;
      net_profit_rs: number; bad_year_profit_rs: number; duration_days: number }[];
    benchmark_classifier?: { recommended_crop: string; confidence: number; note: string } | null;
  };
  yield_prediction: {
    expected_yield_q_per_acre: number; total_production_quintal: number; range_total_quintal: [number, number];
    plot_adjustment_factor: number; model_level: string;
  };
  fertilizer_recommendation: {
    nitrogen_requirement_kg_per_ha: number; phosphorus_requirement_kg_per_ha: number; potassium_requirement_kg_per_ha: number;
    fertilizer_recommendations: { fertilizer: string; quantity_kg: number; bags: number; bag_size_kg: number; cost_rs: number;
      kg_per_acre: number }[];
    total_cost_rs: number; schedule: string[]; additional_advice: string[];
  };
  cost_estimation: { cost_breakdown_rs: Record<string, number>; total_cost_rs: number; cost_per_acre_rs: number };
  revenue_estimation: { price_per_quintal_rs: number; price_source: string; gross_revenue_rs: number; price_note?: string; msp_rs?: number };
  profit_estimation: { net_profit_rs: number; profit_per_acre_rs: number; roi_pct: number | null;
    bad_year_profit_rs: number; good_year_profit_rs: number; break_even_yield_q_per_acre: number | null;
    break_even_price_per_quintal_rs?: number | null };
  profit_sharing: { scenarios: Scenario[]; recommended_farmer_share_pct: number; recommendation_reason: string;
    selected: Scenario; disclaimer: string; land_value_this_season_rs: number; viable?: boolean };
  explainability: { why_this_crop: string[]; limiting_factors: { factor: string; advice: string }[];
    yield_reasoning: string; suitability_factors: Record<string, number> };
  value_sources: Record<string, string>;
  assumptions: string[];
  warnings: string[];
  disclaimer: string;
}

export interface LeaseRequest {
  id: number; land_id: number; land_title?: string; farmer_id: number; farmer_name?: string; season: Season;
  proposed_crop?: string | null; proposed_farmer_share: number; settlement_mode: string; message?: string | null;
  status: string; response_note?: string | null; created_at: string; farm_plan_id?: number | null;
}

export interface Agreement {
  id: number; land_id: number; farmer_id: number; owner_id: number; crop: string; season: string;
  start_date: string; end_date: string; farmer_share_pct: number; settlement_mode: string;
  owner_pays: Record<string, number>; status: string; owner_accepted_at?: string | null;
  farmer_accepted_at?: string | null; settlement?: any; harvest_quantity_q?: number | null;
}

export interface Notification { id: number; title: string; body: string; kind: string; read: boolean; created_at: string }
