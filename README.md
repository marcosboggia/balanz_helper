## balanz_calculator (xlsx reader)

Tiny Python helper script to read an `.xlsx` file and print a small **Ingresos/Egresos** summary.
Use the exported xlsx from Balanz webpage: 
1. Go to "Detalle" -> "Movimientos" 
2. Set period 
3. Set "Tipo" to "Tesoreía"
4. Click descargar

### What it prints

It looks for rows where:

- **Ingresos**: `Descripcion` contains **"Recibo de Cobro"**
- **Egresos**: `Descripcion` (or `Description`) contains **"Comprobante de Pago"**

For each section it prints **two lists**:

- **Dólares**: `Concertacion` + `Importe` and a **Total Dólares**
- **Pesos**: `Concertacion` + `Importe` and a **Total Pesos**

Output is rendered using **Rich** (nice terminal tables). If `rich` is not installed, it falls back to a basic ASCII output.

### Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Run

```bash
python read_xlsx.py /path/to/file.xlsx
```

Pick a sheet (name or index):

```bash
python read_xlsx.py /path/to/file.xlsx --sheet 0
python read_xlsx.py /path/to/file.xlsx --sheet "Sheet1"
```


