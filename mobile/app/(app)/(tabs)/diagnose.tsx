// RESERVED: A5 Diagnose tab, crop -> plant part -> plot (diagnose/result agent). Placeholder with dev entry
// points to the reserved routes; replace this file's content.
import { ComingSoon } from '@/src/placeholder';

export default function DiagnoseTab() {
  return (
    <ComingSoon
      title="Diagnose"
      back={false}
      links={[
        { label: 'A6 /diagnose/capture', href: '/diagnose/capture' },
        { label: 'A7 /diagnose/analysing', href: '/diagnose/analysing' },
        { label: 'A8 /result/[id]', href: { pathname: '/result/[id]', params: { id: 'sample' } } },
        { label: 'A9 /advice/[id]', href: { pathname: '/advice/[id]', params: { id: 'tomato_leaf_late_blight' } } },
        { label: 'A11 /history/[id]', href: { pathname: '/history/[id]', params: { id: 'sample' } } },
        { label: 'A12 /plot/new', href: '/plot/new' },
        { label: 'A13 /plot/[id]', href: { pathname: '/plot/[id]', params: { id: '1' } } },
      ]}
    />
  );
}
