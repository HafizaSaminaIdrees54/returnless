import React, { useMemo, useState } from 'react';
import { Check, CircleAlert, Info, Plus, Trash2, X } from 'lucide-react';
import './ProductModal.css';

type Column = { key: string; label: string; help: string };
type FormRow = { id?: number; label: string; chest: string | number | null; waist: string | number | null; hip: string | number | null; length: string | number | null; inseam: string | number | null; shoulder: string | number | null; measurements: Record<string, string | number | null> };
const baseKeys = ['chest', 'waist', 'hip', 'length', 'inseam', 'shoulder'];
const reservedMeasurementKeys = [...baseKeys, 'bust', 'sleeve_length', 'outseam', 'dress_length'];
const templates: Record<string, Column[]> = {
  shirts: [
    { key: 'chest', label: 'Chest', help: 'Measure around the garment across the chest area, below the armholes.' },
    { key: 'waist', label: 'Waist', help: 'Measure across the garment at its narrowest waist point.' },
    { key: 'shoulder', label: 'Shoulder', help: 'Measure from one shoulder seam to the other.' },
    { key: 'length', label: 'Length', help: 'Measure from the high shoulder point to the bottom hem.' },
    { key: 'sleeve_length', label: 'Sleeve length', help: 'Measure from the shoulder seam to the sleeve end.' },
  ],
  trousers: [
    { key: 'waist', label: 'Waist', help: 'Measure across the waistband, then double the flat measurement.' },
    { key: 'hip', label: 'Hip', help: 'Measure around the garment at the fullest part of the hip.' },
    { key: 'inseam', label: 'Inseam', help: 'Measure from the crotch seam to the bottom of the inside leg.' },
    { key: 'outseam', label: 'Outseam', help: 'Measure from the top of the waistband down the outside leg to the hem.' },
  ],
  dresses: [
    { key: 'bust', label: 'Bust', help: 'Measure around the garment at the fullest part of the bust.' },
    { key: 'waist', label: 'Waist', help: 'Measure around the garment at the narrowest waist point.' },
    { key: 'hip', label: 'Hip', help: 'Measure around the garment at the fullest part of the hip.' },
    { key: 'shoulder', label: 'Shoulder', help: 'Measure from one shoulder seam to the other.' },
    { key: 'dress_length', label: 'Dress length', help: 'Measure from the high shoulder point to the dress hem.' },
  ],
  tops: [
    { key: 'bust', label: 'Bust', help: 'Measure around the garment at the fullest part of the bust.' },
    { key: 'waist', label: 'Waist', help: 'Measure around the garment at its narrowest waist point.' },
    { key: 'shoulder', label: 'Shoulder', help: 'Measure from one shoulder seam to the other.' },
    { key: 'length', label: 'Length', help: 'Measure from the high shoulder point to the bottom hem.' },
    { key: 'sleeve_length', label: 'Sleeve length', help: 'Measure from the shoulder seam to the sleeve end.' },
  ],
  outerwear: [
    { key: 'chest', label: 'Chest', help: 'Measure around the garment across the chest area, below the armholes.' },
    { key: 'waist', label: 'Waist', help: 'Measure across the garment at its narrowest waist point.' },
    { key: 'shoulder', label: 'Shoulder', help: 'Measure from one shoulder seam to the other.' },
    { key: 'length', label: 'Length', help: 'Measure from the high shoulder point to the bottom hem.' },
    { key: 'sleeve_length', label: 'Sleeve length', help: 'Measure from the shoulder seam to the sleeve end.' },
  ],
};
const defaultTemplate = [
  { key: 'chest', label: 'Chest', help: 'Measure around the garment across the chest area.' },
  { key: 'waist', label: 'Waist', help: 'Measure around the garment at its narrowest point.' },
  { key: 'hip', label: 'Hip', help: 'Measure around the garment at the fullest part of the hip.' },
  { key: 'length', label: 'Length', help: 'Measure from the high shoulder point to the bottom hem.' },
];
const keyFor = (category: string) => {
  const value = category.toLowerCase();
  if (/dress/.test(value)) return 'dresses';
  if (/jean|trouser|pants/.test(value)) return 'trousers';
  if (/shirt/.test(value)) return 'shirts';
  if (/top|blouse/.test(value)) return 'tops';
  if (/jacket|coat|outerwear/.test(value)) return 'outerwear';
  return 'default';
};
const templateFor = (category: string) => templates[keyFor(category)] || defaultTemplate;
const newRow = (label = ''): FormRow => ({ label, chest: '', waist: '', hip: '', length: '', inseam: '', shoulder: '', measurements: {} });
const normalizeProduct = (product: any) => product ? {
  ...product,
  size_unit: product.size_unit || 'cm',
  custom_measurements: product.custom_measurements || [],
  size_rows: (product.size_rows || []).map((row: any) => ({ ...newRow(), ...row, measurements: row.measurements || {} })),
} : {
  name: '', sku: '', category: 'Shirts', description: '', cut: 'Regular', stretch: false, size_unit: 'cm', custom_measurements: [],
  size_rows: ['S', 'M', 'L', 'XL', 'XXL'].map(size => newRow(size)),
};
const slug = (label: string) => label.trim().toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');

function Field({ label, value, onChange, ...props }: { label: string; value: any; onChange: (value: string) => void; [key: string]: any }) {
  return <label className="field"><span>{label}</span><input value={value ?? ''} onChange={event => onChange(event.target.value)} required {...props}/></label>;
}

export default function ProductModal({ product, onClose, onSave }: { product: any; onClose: () => void; onSave: (payload: any) => Promise<void> }) {
  const [form, setForm] = useState<any>(() => normalizeProduct(product));
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [customLabel, setCustomLabel] = useState('');
  const [customError, setCustomError] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const template = useMemo(() => templateFor(form.category), [form.category]);
  const customColumns: Column[] = (form.custom_measurements || []).map((column: any) => ({
    ...column,
    help: `Optional custom measurement: ${column.label}. Measure the garment consistently at this point.`,
  }));
  const columns = [...template, ...customColumns.filter(column => !template.some(item => item.key === column.key))];
  const setField = (field: string, value: any) => setForm((current: any) => ({ ...current, [field]: value }));
  const getValue = (row: FormRow, key: string) => baseKeys.includes(key) ? row[key as keyof FormRow] : row.measurements?.[key];
  const updateValue = (index: number, key: string, value: string) => setForm((current: any) => ({
    ...current,
    size_rows: current.size_rows.map((row: FormRow, i: number) => i !== index ? row : baseKeys.includes(key)
      ? { ...row, [key]: value }
      : { ...row, measurements: { ...row.measurements, [key]: value } }),
  }));
  const addRow = () => {
    const used = new Set(form.size_rows.map((row: FormRow) => row.label.trim().toUpperCase()));
    const nextSize = ['S', 'M', 'L', 'XL', 'XXL', '3XL', '4XL', '5XL'].find(size => !used.has(size)) || '';
    setForm((current: any) => ({ ...current, size_rows: [...current.size_rows, newRow(nextSize)] }));
  };
  const removeRow = (index: number) => setForm((current: any) => ({ ...current, size_rows: current.size_rows.filter((_: FormRow, i: number) => i !== index) }));
  const changeUnit = (nextUnit: string) => {
    if (nextUnit === form.size_unit) return;
    const factor = nextUnit === 'in' ? 1 / 2.54 : 2.54;
    const convert = (value: any) => value === '' || value === null || value === undefined || !Number.isFinite(Number(value)) ? value : Number((Number(value) * factor).toFixed(2));
    setForm((current: any) => ({
      ...current,
      size_unit: nextUnit,
      size_rows: current.size_rows.map((row: FormRow) => ({
        ...row,
        ...Object.fromEntries(baseKeys.map(key => [key, convert(row[key as keyof FormRow])])),
        measurements: Object.fromEntries(Object.entries(row.measurements || {}).map(([key, value]) => [key, convert(value)])),
      })),
    }));
  };
  const addCustomColumn = () => {
    const label = customLabel.trim();
    const key = slug(label);
    if (!label) return setCustomError('Enter a column name.');
    if (!key) return setCustomError('Use a name with letters or numbers.');
    const takenKeys = new Set([...template.map(column => column.key), ...(form.custom_measurements || []).map((column: any) => column.key)]);
    const takenLabels = new Set([...template.map(column => column.label.toLowerCase()), ...(form.custom_measurements || []).map((column: any) => column.label.toLowerCase())]);
    if (reservedMeasurementKeys.includes(key) || takenKeys.has(key) || takenLabels.has(label.toLowerCase())) return setCustomError('That measurement already exists in this chart.');
    setForm((current: any) => ({ ...current, custom_measurements: [...(current.custom_measurements || []), { key, label }] }));
    setCustomLabel(''); setCustomError('');
  };
  const removeCustomColumn = (key: string) => setForm((current: any) => ({
    ...current,
    custom_measurements: current.custom_measurements.filter((column: any) => column.key !== key),
    size_rows: current.size_rows.map((row: FormRow) => { const measurements = { ...row.measurements }; delete measurements[key]; return { ...row, measurements }; }),
  }));
  const validate = () => {
    const next: Record<string, string> = {};
    if (!form.size_rows.length) next.chart = 'Add at least one size row.';
    const seen = new Map<string, number>();
    form.size_rows.forEach((row: FormRow, index: number) => {
      const label = row.label.trim();
      const normalized = label.toLowerCase();
      if (!label) next[`row.${index}.label`] = 'Enter a size label.';
      else if (seen.has(normalized)) {
        next[`row.${index}.label`] = 'Size labels must be unique.';
        next[`row.${seen.get(normalized)}.label`] = 'Size labels must be unique.';
      } else seen.set(normalized, index);
      for (const column of columns) {
        const value = getValue(row, column.key);
        const required = template.some(item => item.key === column.key);
        const path = `row.${index}.${column.key}`;
        if ((value === '' || value === null || value === undefined) && required) next[path] = `${column.label} is required.`;
        else if (value !== '' && value !== null && value !== undefined && (!Number.isFinite(Number(value)) || Number(value) <= 0)) next[path] = 'Enter a positive number.';
      }
    });
    setErrors(next);
    return Object.keys(next).length === 0;
  };
  const submit = async (event: React.FormEvent) => {
    event.preventDefault(); setError('');
    if (!validate()) { setError('Please correct the highlighted size chart fields.'); return; }
    setBusy(true);
    const payload = {
      ...form,
      size_rows: form.size_rows.map((row: FormRow) => ({
        ...row,
        label: row.label.trim(),
        ...Object.fromEntries(baseKeys.map(key => [key, row[key as keyof FormRow] === '' || row[key as keyof FormRow] == null ? null : Number(row[key as keyof FormRow])])),
        measurements: Object.fromEntries(Object.entries(row.measurements || {}).map(([key, value]) => [key, value === '' || value == null ? null : Number(value)])),
      })),
    };
    try { await onSave(payload); } catch (cause: any) { setError(typeof cause?.message === 'string' ? cause.message : 'Could not save the product. Please check the chart and try again.'); }
    finally { setBusy(false); }
  };
  const categoryOptions = ['Shirts', 'Jeans / Trousers', 'Trousers', 'Dresses', 'Tops', 'Outerwear', 'Apparel'];

  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <form className="modal product-modal" noValidate onSubmit={submit}>
      <button type="button" className="close" onClick={onClose} aria-label="Close"><X/></button>
      <div className="product-modal-heading"><div><p className="eyebrow teal">CATALOGUE SETUP</p><h2>{product ? 'Edit product' : 'Add a product'}</h2><p>Enter product details and a clear garment size chart.</p></div></div>
      <div className="form-grid">
        <Field label="Product name" value={form.name} onChange={value => setField('name', value)}/>
        <Field label="SKU" value={form.sku} onChange={value => setField('sku', value)}/>
        <label className="field"><span>Category</span><input list="size-chart-categories" value={form.category} onChange={event => setField('category', event.target.value)} required/><datalist id="size-chart-categories">{categoryOptions.map(category => <option value={category} key={category}/>)}</datalist></label>
        <label className="field"><span>Cut</span><select value={form.cut} onChange={event => setField('cut', event.target.value)}><option>Slim</option><option>Regular</option><option>Relaxed</option></select></label>
      </div>
      <label className="field product-description"><span>Description</span><textarea value={form.description} onChange={event => setField('description', event.target.value)}/></label>
      <label className="toggle"><input type="checkbox" checked={form.stretch} onChange={event => setField('stretch', event.target.checked)}/><span></span> Stretch fabric</label>

      <section className="size-editor">
        <div className="size-editor-title"><div><h3>Size chart</h3><p>Measurements update with the selected category. Values are preserved when you switch categories.</p></div>
          <label className="unit-select"><span>Measurement unit</span><select value={form.size_unit} onChange={event => changeUnit(event.target.value)}><option value="cm">Centimeters (cm)</option><option value="in">Inches (in)</option></select></label>
        </div>
        <div className="chart-toolbar"><span>{templateFor(form.category).map(column => column.label).join(' · ')}</span><button type="button" onClick={addRow}><Plus size={15}/> Add size</button></div>
        <div className="size-chart-table-wrap"><table className="size-chart-table"><thead><tr><th className="size-label-heading">Size</th>{columns.map(column => <th key={column.key}><span>{column.label}<button type="button" className="measurement-info" data-tooltip={column.help} aria-label={`How to measure ${column.label}`} title={column.help}><Info size={13}/></button></span></th>)}<th className="row-actions-heading">Action</th></tr></thead>
          <tbody>{form.size_rows.map((row: FormRow, index: number) => <tr key={row.id ?? `row-${index}`}>
            <td><input className={errors[`row.${index}.label`] ? 'invalid' : ''} value={row.label} aria-label={`Size label row ${index + 1}`} onChange={event => setForm((current: any) => ({ ...current, size_rows: current.size_rows.map((r: FormRow, i: number) => i === index ? { ...r, label: event.target.value } : r) }))}/>{errors[`row.${index}.label`]&&<small className="cell-error">{errors[`row.${index}.label`]}</small>}</td>
            {columns.map(column => { const required = template.some(item => item.key === column.key); const path = `row.${index}.${column.key}`; return <td key={column.key}><input type="number" min="0.01" step="0.01" inputMode="decimal" className={errors[path] ? 'invalid' : ''} value={String(getValue(row, column.key) ?? '')} aria-label={`${column.label} for ${row.label || `row ${index + 1}`} in ${form.size_unit}`} placeholder={required ? 'Required' : 'Optional'} onChange={event => updateValue(index, column.key, event.target.value)}/>{errors[path]&&<small className="cell-error">{errors[path]}</small>}</td>; })}
            <td><button className="delete-size-row" type="button" onClick={() => removeRow(index)} aria-label={`Delete size ${row.label || index + 1}`} title="Delete size row"><Trash2 size={15}/></button></td>
          </tr>)}</tbody></table></div>
        {errors.chart&&<p className="inline-chart-error"><CircleAlert size={14}/>{errors.chart}</p>}
        <div className="custom-column-row"><div className="custom-column-add"><label className="field"><span>Optional custom measurement</span><input value={customLabel} onChange={event => setCustomLabel(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); addCustomColumn(); } }} placeholder="e.g. Cuff width"/></label><button type="button" className="button soft" onClick={addCustomColumn}><Plus size={15}/> Add column</button></div>{customError&&<small className="cell-error">{customError}</small>}
          {!!customColumns.length&&<div className="custom-column-list">{customColumns.map(column=><span key={column.key}>{column.label}<button type="button" onClick={()=>removeCustomColumn(column.key)} aria-label={`Remove ${column.label} column`}><X size={12}/></button></span>)}</div>}
        </div>
      </section>
      {error&&<p className="form-error"><CircleAlert size={15}/>{error}</p>}
      <div className="product-modal-footer"><button type="button" className="button soft" onClick={onClose}>Cancel</button><button className="button primary" disabled={busy}>{busy?'Saving…':'Save product'} <Check size={16}/></button></div>
    </form>
  </div>;
}
