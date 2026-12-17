/** The analyses a dataset offers, in menu order. `module` matches the API's `unavailable` keys. */
export const ANALYSES: { kind: string; title: string; module?: string }[] = [
  { kind: 'forecast', title: 'Sales forecast' },
  { kind: 'segments', title: 'Customer segments', module: 'segmentation' },
  { kind: 'churn', title: 'Churn risk', module: 'churn' },
  { kind: 'anomalies', title: 'Unusual sales' },
]
