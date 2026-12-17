import Plotly from 'plotly.js-basic-dist-min'
import createPlotlyComponent from 'react-plotly.js/factory'
import type { ChartData } from '../api/datasets'

const Plot = createPlotlyComponent(Plotly)

export default function Chart({ figure }: { figure: ChartData['figure'] }) {
  return (
    <Plot
      data={figure.data}
      layout={{ ...figure.layout, autosize: true }}
      config={{ responsive: true, displayModeBar: false }}
      useResizeHandler
      style={{ width: '100%' }}
    />
  )
}
