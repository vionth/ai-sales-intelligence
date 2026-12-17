import { DataTable } from './DataTable'

export function PreviewTable({ columns, rows }: { columns: string[]; rows: Record<string, string>[] }) {
  const cells = rows.map((row) => columns.map((column) => row[column]))
  return <DataTable caption="First rows of your file" columns={columns} rows={cells} />
}
