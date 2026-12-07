import { useMemo, useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { rs } from '@/lib/api';
import { useT } from '@/lib/i18n';
import { cropLabel } from '@/lib/store';
import { FarmPlan } from '@/lib/types';

import { Badge, Bar, C, Card, Chips, H1, H2, Muted, Note, Row, Stat, T } from './ui';

const HEAD: Record<string, string> = {
  seeds: 'Seeds', fertilizer: 'Fertilizer', pesticide: 'Pesticides', labour: 'Labour', irrigation: 'Irrigation',
  machinery: 'Machinery', other: 'Other',
};

export function PlanView({ plan }: { plan: FarmPlan }) {
  const t = useT();
  const cr = plan.crop_recommendation;
  const y = plan.yield_prediction;
  const pe = plan.profit_estimation;
  const sh = plan.profit_sharing;
  const [pct, setPct] = useState<number>(sh.selected.farmer_share_pct);
  const [mode, setMode] = useState<'produce' | 'profit'>('produce');
  const [showMore, setShowMore] = useState(false);
  const sc = useMemo(() => sh.scenarios.find((s) => s.farmer_share_pct === pct) || sh.selected, [pct, sh]);
  const costMax = Math.max(...Object.values(plan.cost_estimation.cost_breakdown_rs), 1);
  const altMax = Math.max(pe.net_profit_rs, ...cr.alternatives.map((a) => Math.abs(a.net_profit_rs)), 1);

  return (
    <View style={{ gap: 12 }}>
      {/* ---------------- crop */}
      <Card style={{ backgroundColor: C.green, borderColor: C.green }}>
        <Text style={{ color: '#CFE8D8', fontSize: 13 }}>{cr.chosen_by_user ? 'Your crop' : t('Recommended crop')} · {cr.season}</Text>
        <Text style={{ color: '#fff', fontSize: 26, fontWeight: '800' }}>{cropLabel(cr.recommended_crop)}</Text>
        <Row style={{ gap: 8, flexWrap: 'wrap' }}>
          {cr.confidence !== null && <Pill text={`${cr.chosen_by_user ? 'Beats other local crops' : 'Confidence'} ${Math.round((cr.confidence || 0) * 100)}%`} />}
          <Pill text={`${t('Suitability')} ${Math.round(cr.suitability_score)}/100`} />
          <Pill text={`${cr.grown_locally_area_share_pct}% of local area`} />
          <Pill text={`${cr.duration_days} days`} />
        </Row>
      </Card>
      {!cr.chosen_by_user && cr.confidence !== null && cr.confidence < 0.6 && (
        <Note>Close call: the next option is almost as good. Compare the alternatives below.</Note>
      )}
      {cr.chosen_by_user && cr.confidence !== null && cr.confidence < 0.5 && (
        <Note>You chose this crop. Another local crop looks more profitable - see the comparison below.</Note>
      )}

      {/* ---------------- numbers */}
      <Row style={{ gap: 10, flexWrap: 'wrap' }}>
        <Stat label={t('Expected production')} value={`${y.total_production_quintal} q`}
          sub={`${y.expected_yield_q_per_acre} q/acre · range ${y.range_total_quintal[0]}–${y.range_total_quintal[1]} q`} />
        <Stat label={t('Revenue')} value={rs(plan.revenue_estimation.gross_revenue_rs)}
          sub={`@ ${rs(plan.revenue_estimation.price_per_quintal_rs)}/q${plan.revenue_estimation.msp_rs && plan.revenue_estimation.msp_rs !== plan.revenue_estimation.price_per_quintal_rs ? ` (MSP ${rs(plan.revenue_estimation.msp_rs)})` : ''}`} />
      </Row>
      <Row style={{ gap: 10, flexWrap: 'wrap' }}>
        <Stat label={t('Cost')} value={rs(plan.cost_estimation.total_cost_rs)} sub={`${rs(plan.cost_estimation.cost_per_acre_rs)}/acre`} />
        <Stat label={t('Net profit')} value={rs(pe.net_profit_rs)} color={pe.net_profit_rs >= 0 ? C.green : C.red}
          sub={`bad year ${rs(pe.bad_year_profit_rs)} · ROI ${pe.roi_pct ?? '-'}%`} />
      </Row>
      {pe.break_even_price_per_quintal_rs ? (
        <Muted>Break-even: you need at least {rs(pe.break_even_price_per_quintal_rs)}/q or {pe.break_even_yield_q_per_acre} q/acre to cover costs.
          {plan.revenue_estimation.price_note ? ` Price: ${plan.revenue_estimation.price_note}.` : ''}</Muted>
      ) : null}

      {/* ---------------- why */}
      <Card>
        <H2>Why this crop?</H2>
        {plan.explainability.why_this_crop.map((w, i) => <T key={i}>• {w}</T>)}
        <Muted>{plan.explainability.yield_reasoning}</Muted>
        {plan.explainability.limiting_factors.map((l, i) => <Note key={i}>{l.advice}</Note>)}
      </Card>

      {/* ---------------- fertilizer */}
      <Card>
        <H2>{t('Fertilizer')} plan</H2>
        <Muted>Need per hectare: N {plan.fertilizer_recommendation.nitrogen_requirement_kg_per_ha} · P₂O₅ {plan.fertilizer_recommendation.phosphorus_requirement_kg_per_ha} · K₂O {plan.fertilizer_recommendation.potassium_requirement_kg_per_ha} kg</Muted>
        {plan.fertilizer_recommendation.fertilizer_recommendations.map((f) => (
          <Row key={f.fertilizer} style={{ justifyContent: 'space-between', paddingVertical: 4, borderBottomWidth: 1, borderColor: C.border }}>
            <T style={{ fontWeight: '700', width: 60 }}>{f.fertilizer}</T>
            <T>{f.quantity_kg} kg</T>
            <T>{f.bags} × {f.bag_size_kg} kg</T>
            <T>{rs(f.cost_rs)}</T>
          </Row>
        ))}
        {plan.fertilizer_recommendation.schedule.map((s, i) => <Muted key={i}>• {s}</Muted>)}
        {plan.fertilizer_recommendation.additional_advice.map((s, i) => <Muted key={`a${i}`}>✓ {s}</Muted>)}
      </Card>

      {/* ---------------- cost */}
      <Card>
        <H2>Cost breakdown</H2>
        {Object.entries(plan.cost_estimation.cost_breakdown_rs).filter(([, v]) => v > 0).map(([k, v]) => (
          <Bar key={k} label={HEAD[k] || k} value={v} max={costMax} color={C.soil} right={rs(v)} />
        ))}
      </Card>

      {/* ---------------- sharing */}
      <Card>
        <Row style={{ justifyContent: 'space-between' }}>
          <H2>{t('Profit sharing')}</H2>
          {sh.viable === false ? <Badge text="Loss expected" tone="red" /> : <Badge text={`AI suggests ${sh.recommended_farmer_share_pct}% farmer`} />}
        </Row>
        <Chips options={sh.scenarios.map((s) => s.farmer_share_pct)} value={pct} onChange={setPct}
          format={(v) => `${v}:${100 - Number(v)}`} label="Farmer : Owner" />
        <Muted>{sc.template}</Muted>
        <Chips options={['produce', 'profit'] as const} value={mode} onChange={setMode}
          format={(v) => (v === 'produce' ? 'Produce share' : 'Profit share (cost-adjusted)')} />
        <Row style={{ gap: 10, flexWrap: 'wrap' }}>
          {mode === 'produce' ? (<>
            <Stat label={`${t('Owner')} invests → nets`} value={rs(sc.produce_share_mode.owner_net_rs)}
              sub={`invests ${rs(sc.owner_expenses_rs)}, gets ${rs(sc.produce_share_mode.owner_gross_income_rs)} · after land's rent value ${rs(sc.produce_share_mode.owner_net_after_land_value_rs)}`} />
            <Stat label={`${t('Farmer')} invests → nets`} value={rs(sc.produce_share_mode.farmer_net_rs)} sub={`invests ${rs(sc.farmer_expenses_rs)}, gets ${rs(sc.produce_share_mode.farmer_gross_income_rs)}`} />
          </>) : (<>
            <Stat label={`${t('Owner')} settlement`} value={rs(sc.profit_share_mode.owner_final_settlement_rs)} sub={`profit share ${rs(sc.profit_share_mode.owner_profit_share_rs)}`} />
            <Stat label={`${t('Farmer')} settlement`} value={rs(sc.profit_share_mode.farmer_final_settlement_rs)} sub={`profit share ${rs(sc.profit_share_mode.farmer_profit_share_rs)}`} />
          </>)}
        </Row>
        {sc.bad_year && mode === 'produce' && (
          <Muted>Bad year: owner {rs(sc.bad_year.produce_share_mode.owner_net_rs)}, farmer {rs(sc.bad_year.produce_share_mode.farmer_net_rs)}</Muted>
        )}
        <Row style={{ gap: 10, alignItems: 'flex-start' }}>
          <View style={{ flex: 1, gap: 4 }}>
            <T style={{ fontWeight: '700', color: C.soil }}>{t('Owner provides')}</T>
            {sc.responsibility_allocation.owner.map((r) => <Muted key={r}>• {r}</Muted>)}
          </View>
          <View style={{ flex: 1, gap: 4 }}>
            <T style={{ fontWeight: '700', color: C.green }}>{t('Farmer provides')}</T>
            {sc.responsibility_allocation.farmer.map((r) => <Muted key={r}>• {r}</Muted>)}
          </View>
        </Row>
        <Muted style={{ fontSize: 11 }}>Land counted at {rs(sh.land_value_this_season_rs)} for this season (lease-rent value). {sh.recommendation_reason} {sh.disclaimer}</Muted>
      </Card>

      {sh.viable === false && <Note>{sh.recommendation_reason}</Note>}
      {!!cr.opportunities?.length && (
        <Card>
          <H2>Opportunities (rarely grown here)</H2>
          {cr.opportunities.map((o) => <Muted key={o.crop}>• {cropLabel(o.crop)}: {rs(o.net_profit_rs)} expected, only {o.local_area_share_pct}% of local area. {o.note}</Muted>)}
        </Card>
      )}

      {/* ---------------- alternatives */}
      {cr.alternatives.length > 0 && (
        <Card>
          <H2>Other crops for this land</H2>
          {cr.alternatives.map((a) => (
            <Bar key={a.crop} label={`${cropLabel(a.crop)} · ${a.expected_yield_q_per_acre} q/acre`} value={a.net_profit_rs}
              max={altMax} color={C.leaf} right={rs(a.net_profit_rs)} />
          ))}
          <Bar label={`${cropLabel(cr.recommended_crop)} (recommended)`} value={pe.net_profit_rs} max={altMax} right={rs(pe.net_profit_rs)} />
        </Card>
      )}

      {plan.warnings.length > 0 && <Card><H2>{t('Warnings')}</H2>{plan.warnings.map((w, i) => <Note key={i}>{w}</Note>)}</Card>}

      <Pressable onPress={() => setShowMore(!showMore)}><Text style={{ color: C.green, fontWeight: '600' }}>{showMore ? 'Hide' : 'Show'} assumptions & data sources</Text></Pressable>
      {showMore && (
        <Card>
          {plan.assumptions.map((a, i) => <Muted key={i}>• {a}</Muted>)}
          <H2>Where each number comes from</H2>
          {Object.entries(plan.value_sources).map(([k, v]) => <Muted key={k}>{k.replace(/_/g, ' ')}: {v}</Muted>)}
          {cr.benchmark_classifier && (
            <Muted>Model 1 (Kaggle classifier) opinion: {cr.benchmark_classifier.recommended_crop} ({Math.round(cr.benchmark_classifier.confidence * 100)}%). {cr.benchmark_classifier.note}</Muted>
          )}
        </Card>
      )}
      <Muted style={{ fontSize: 11, textAlign: 'center' }}>{plan.disclaimer}</Muted>
    </View>
  );
}

const Pill = ({ text }: { text: string }) => (
  <Text style={{ color: '#fff', backgroundColor: 'rgba(255,255,255,0.18)', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 12, fontSize: 12, overflow: 'hidden' }}>{text}</Text>
);

export const PlanTitle = ({ title }: { title: string }) => <H1>{title}</H1>;
