import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Lightbulb, ShieldCheck, AlertTriangle, TrendingDown, Calendar, FileText, Sparkles } from 'lucide-react';
import clsx from 'clsx';
import { Layout } from '../components/Layout';
import { Button } from '../components/Button';
import { ResearchPanel } from '../components/ResearchPanel';
import { researchRecommendation } from '../api/client';
import type { AppState } from '../store/useAppStore';

interface Props {
  state: AppState;
}

interface Rec {
  id: string;
  icon: React.ReactNode;
  priority: 'high' | 'medium' | 'low';
  title: string;
  detail: string;
  action?: string;
  /** Question sent to Perplexity when the user clicks "Get latest guidance". */
  researchQuery?: string;
}

const PRIORITY_STYLE = {
  high:   'border-red-200 bg-red-50',
  medium: 'border-amber-200 bg-amber-50',
  low:    'border-blue-200 bg-blue-50',
};
const PRIORITY_BADGE = {
  high:   'bg-red-100 text-red-700',
  medium: 'bg-amber-100 text-amber-700',
  low:    'bg-blue-100 text-blue-700',
};
const PRIORITY_LABEL = { high: 'High priority', medium: 'Review', low: 'Optimisation' };

function useRecommendations(state: AppState): Rec[] {
  return useMemo(() => {
    const recs: Rec[] = [];
    const summ = state.complianceSummary;
    const disposals = state.disposals;
    const flags = state.complianceResults.flatMap(r => r.flags);
    const currency = state.currency;

    // --- Short-term gains that could be deferred --------------------------
    const shortTermGain = disposals
      .filter(d => d.matches.some(m => {
        const days = (new Date(d.disposed_at).getTime() - new Date(m.lot.acquired_at).getTime()) / 86400000;
        return days <= 365;
      }))
      .reduce((acc, d) => acc + parseFloat(d.gain_loss), 0);

    if (shortTermGain > 500) {
      recs.push({
        id: 'short-term',
        priority: 'high',
        icon: <TrendingDown size={18} />,
        title: `${new Intl.NumberFormat('en-US', { style: 'currency', currency }).format(shortTermGain)} in short-term gains`,
        detail:
          'These are taxed as ordinary income in the US. Consider whether any positions can ' +
          'be held past the one-year mark before disposal to qualify for preferential long-term rates.',
        action: 'Hold positions past the 1-year threshold where possible.',
        researchQuery:
          'What are the current short-term vs long-term capital gains tax rates for ' +
          'cryptocurrency, including the holding-period threshold and current ordinary-income brackets?',
      });
    }

    // --- Tax-loss harvesting opportunity ----------------------------------
    const unrealizedLossCandidates = disposals.filter(d => parseFloat(d.gain_loss) < -100);
    if (unrealizedLossCandidates.length > 0) {
      const totalLoss = unrealizedLossCandidates.reduce((acc, d) => acc + parseFloat(d.gain_loss), 0);
      recs.push({
        id: 'tlh',
        priority: 'medium',
        icon: <Lightbulb size={18} />,
        title: 'Tax-loss harvesting opportunity',
        detail:
          `${unrealizedLossCandidates.length} disposal(s) recorded losses totalling ` +
          `${new Intl.NumberFormat('en-US', { style: 'currency', currency }).format(Math.abs(totalLoss))}. ` +
          'These losses can offset capital gains. Confirm wash-sale rules do not apply (crypto is ' +
          'currently exempt from wash-sale in the US under IRS Notice 2014-21).',
        action: 'Pair losses against gains before year-end to reduce net taxable income.',
        researchQuery:
          'Does the wash-sale rule (IRC § 1091) currently apply to cryptocurrency disposals? ' +
          'Has there been any legislative change extending it to digital assets?',
      });
    }

    // --- Missing FMV flags -----------------------------------------------
    if (flags.filter(f => f === 'missing_fmv_at_receipt').length > 0) {
      const count = flags.filter(f => f === 'missing_fmv_at_receipt').length;
      recs.push({
        id: 'fmv',
        priority: 'high',
        icon: <AlertTriangle size={18} />,
        title: `${count} transaction(s) missing FMV at receipt`,
        detail:
          'Staking rewards, mining income, and airdrops must be recognized at fair market value ' +
          'on the date received. Without this data, income may be under-reported.',
        action: 'Source historical price data for the missing dates (e.g. CoinGecko API).',
        researchQuery:
          'Per IRS Notice 2014-21 and Rev. Rul. 2023-14, what is the rule for recognising ' +
          'fair market value of cryptocurrency staking rewards and airdrops at receipt?',
      });
    }

    // --- 1099-DA crosscheck -----------------------------------------------
    if (flags.filter(f => f === 'crosscheck_1099_da').length > 0) {
      recs.push({
        id: '1099da',
        priority: 'medium',
        icon: <FileText size={18} />,
        title: '1099-DA broker reporting detected (2025+)',
        detail:
          'Coinbase and Binance are required to file Form 1099-DA for US customers from 2025 onwards. ' +
          'Cross-check the proceeds and basis figures on the forms against this subledger.',
        action: 'Request 1099-DA from broker(s) and reconcile against calculated amounts.',
        researchQuery:
          'What does Form 1099-DA require crypto brokers to report for the current tax year, ' +
          'and what is the effective date for proceeds vs. cost-basis reporting?',
      });
    }

    // --- Carryover basis --------------------------------------------------
    if (flags.includes('carryover_basis_from_donor_required')) {
      recs.push({
        id: 'carryover',
        priority: 'medium',
        icon: <ShieldCheck size={18} />,
        title: 'Gift received — carryover basis documentation needed',
        detail:
          'For crypto received as a gift, the cost basis carries over from the original donor. ' +
          'You need the donor\'s purchase price and date to calculate gain/loss on future disposal.',
        action: 'Obtain written documentation of the donor\'s original cost basis.',
        researchQuery:
          'Per IRC § 1015, what is the carryover-basis rule for property received as a gift, ' +
          'and how does it apply to cryptocurrency?',
      });
    }

    // --- Annual gift exclusion -------------------------------------------
    if (flags.includes('verify_annual_gift_exclusion')) {
      recs.push({
        id: 'gift-excl',
        priority: 'medium',
        icon: <Calendar size={18} />,
        title: 'Gift sent — verify annual exclusion limit',
        detail:
          'Gifts up to the annual exclusion limit (USD 18,000 for 2024) per recipient are not subject ' +
          'to gift tax reporting. Amounts above this require Form 709 filing.',
        action: 'Confirm total gifts to each recipient do not exceed the annual exclusion.',
        researchQuery:
          'What is the current annual gift-tax exclusion amount per recipient under IRC § 2503(b), ' +
          'and what triggers a Form 709 filing requirement?',
      });
    }

    // --- Casualty/theft losses --------------------------------------------
    if (flags.some(f => f === 'post_tcja_casualty_loss_limited')) {
      recs.push({
        id: 'loss',
        priority: 'medium',
        icon: <AlertTriangle size={18} />,
        title: 'Lost/stolen crypto — deduction severely limited post-TCJA',
        detail:
          'The Tax Cuts and Jobs Act (2017) limits personal casualty loss deductions to federally ' +
          'declared disasters. Crypto lost to theft or negligence is generally NOT deductible until 2026.',
        action: 'Do not auto-deduct. Flag for CPA review if disaster declaration applies.',
        researchQuery:
          'Under IRC § 165(h) post-TCJA, what is the current treatment of personal casualty ' +
          'and theft losses for cryptocurrency? Is the 2026 sunset still in effect?',
      });
    }

    // --- UK annual CGT exemption ----------------------------------------
    if (state.country === 'UK' && (summ?.capital_gain_long_count ?? 0) + (summ?.capital_gain_short_count ?? 0) > 0) {
      recs.push({
        id: 'uk-aea',
        priority: 'low',
        icon: <TrendingDown size={18} />,
        title: 'UK Annual CGT Exemption (£3,000 for 2024/25)',
        detail:
          'The Annual Exempt Amount for 2024/25 is £3,000. Net gains below this threshold are not ' +
          'taxable. The allowance has been significantly reduced in recent years — review carefully.',
        action: 'Subtract the annual exempt amount before calculating CGT liability.',
        researchQuery:
          'What is the current UK Capital Gains Tax Annual Exempt Amount and the current CGT rates ' +
          'for cryptocurrency disposals?',
      });
    }

    // --- HIFO recommendation for US high earners -------------------------
    if (state.country === 'US' && state.costBasisMethod !== 'hifo' && shortTermGain > 5000) {
      recs.push({
        id: 'hifo',
        priority: 'low',
        icon: <Lightbulb size={18} />,
        title: 'Consider HIFO cost-basis method',
        detail:
          'Highest-In-First-Out (HIFO) sells your most expensive lots first, minimising realised gains. ' +
          'This can defer tax liability compared to FIFO — especially valuable if you hold lots with ' +
          'different cost bases.',
        action: 'Re-run the Tax Dashboard with HIFO selected and compare the net gain figure.',
        researchQuery:
          'Does the IRS currently allow specific-identification (HIFO) cost basis for cryptocurrency, ' +
          'and what documentation is required under Rev. Rul. 2019-24 / Rev. Proc. 2024-28?',
      });
    }

    // --- Needs review count -----------------------------------------------
    if ((summ?.needs_review_count ?? 0) > 0) {
      recs.push({
        id: 'review',
        priority: 'high',
        icon: <AlertTriangle size={18} />,
        title: `${summ!.needs_review_count} transaction(s) need manual review`,
        detail:
          'These could not be automatically classified — common causes include unknown counterparty ' +
          'for a transfer, unrecognised transaction types, or missing holding-period data.',
        action: 'Review each flagged transaction and assign the correct tax treatment manually.',
      });
    }

    // Always-present reminder if there are disposals
    if (disposals.length > 0 && recs.length < 3) {
      recs.push({
        id: 'records',
        priority: 'low',
        icon: <FileText size={18} />,
        title: 'Maintain transaction records for 7 years',
        detail:
          'The IRS recommends keeping crypto transaction records for at least 3 years (up to 7 for ' +
          'substantial under-reporting). This export and the source CSVs constitute your primary records.',
        action: 'Archive the exported ledger file alongside your source exchange CSVs.',
        researchQuery:
          'What is the IRS record retention requirement for cryptocurrency transactions, and how ' +
          'does the statute of limitations under IRC § 6501 apply to substantial under-reporting?',
      });
    }

    return recs.sort((a, b) => {
      const order = { high: 0, medium: 1, low: 2 };
      return order[a.priority] - order[b.priority];
    });
  }, [state]);
}

export function RecommendationsScreen({ state }: Props) {
  const nav = useNavigate();
  const recs = useRecommendations(state);
  const [activeRec, setActiveRec] = useState<Rec | null>(null);

  return (
    <Layout
      step={4}
      title="Recommendations"
      subtitle="Actionable tax planning suggestions based on your transactions and jurisdiction."
      actions={
        <>
          <Button variant="secondary" onClick={() => nav(-1)}>Back</Button>
          <Button onClick={() => nav('/export')}>Proceed to Export →</Button>
        </>
      }
    >
      <div className="space-y-4">
        {recs.length === 0 ? (
          <div className="text-center py-16 text-gray-400">
            <ShieldCheck size={40} className="mx-auto mb-3 text-green-400" />
            <p className="text-sm font-medium text-gray-600">No specific recommendations</p>
            <p className="text-xs mt-1">Run the Tax Dashboard first to generate recommendations.</p>
          </div>
        ) : (
          <>
            <p className="text-sm text-gray-500">
              {recs.filter(r => r.priority === 'high').length} high-priority ·{' '}
              {recs.filter(r => r.priority === 'medium').length} to review ·{' '}
              {recs.filter(r => r.priority === 'low').length} optimisation opportunities
            </p>

            {recs.map(rec => (
              <div
                key={rec.id}
                className={clsx('border rounded-xl p-5', PRIORITY_STYLE[rec.priority])}
              >
                <div className="flex items-start gap-3">
                  <div className={clsx('mt-0.5 p-1.5 rounded-lg', PRIORITY_BADGE[rec.priority])}>
                    {rec.icon}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <h3 className="font-semibold text-gray-900 text-sm">{rec.title}</h3>
                      <span className={clsx('text-xs px-1.5 py-0.5 rounded font-medium', PRIORITY_BADGE[rec.priority])}>
                        {PRIORITY_LABEL[rec.priority]}
                      </span>
                    </div>
                    <p className="text-sm text-gray-700 leading-relaxed">{rec.detail}</p>
                    {rec.action && (
                      <p className="mt-2 text-xs font-semibold text-gray-600">
                        → {rec.action}
                      </p>
                    )}
                    {rec.researchQuery && (
                      <button
                        onClick={() => setActiveRec(rec)}
                        className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-brand-600 hover:text-brand-700 transition-colors"
                      >
                        <Sparkles size={12} />
                        Get latest guidance
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))}

            <p className="text-xs text-gray-400 italic pt-2">
              Disclaimer: CloudGlider provides computational tax data, not tax advice. Consult a
              licensed CPA or tax attorney before filing.
            </p>
          </>
        )}
      </div>

      {/* Live research drawer */}
      <ResearchPanel
        open={activeRec !== null}
        title={activeRec?.title ?? ''}
        subtitle={`Live ${state.country} tax-law research`}
        cacheKey={activeRec ? `${activeRec.id}:${state.country}` : ''}
        fetcher={() => researchRecommendation(
          activeRec?.researchQuery ?? '',
          state.country,
        )}
        onClose={() => setActiveRec(null)}
      />
    </Layout>
  );
}
