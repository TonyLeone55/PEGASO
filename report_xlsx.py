"""
report_xlsx.py
===============
Esporta i risultati della simulazione in un file Excel (.xlsx) ben
organizzato, con due fogli:

  1. "Dettaglio Lotti"  -> una riga per ogni lotto completato, con
     intestazioni, filtri e formattazione professionale (invece del CSV
     "grezzo").
  2. "Riepilogo"         -> totali per coltura calcolati con FORMULE Excel
     (COUNTIF / SUMIF / AVERAGEIF) che puntano al foglio "Dettaglio Lotti":
     se in futuro modifichi o aggiungi righe nel dettaglio, i totali nel
     riepilogo si aggiornano da soli.
"""

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

FONT_NAME = "Arial"

INTESTAZIONE_FILL = PatternFill(start_color="2E7D32", end_color="2E7D32", fill_type="solid")
INTESTAZIONE_FONT = Font(name=FONT_NAME, bold=True, color="FFFFFF", size=11)
TITOLO_FONT = Font(name=FONT_NAME, bold=True, size=14, color="2E7D32")
SOTTOTITOLO_FONT = Font(name=FONT_NAME, bold=True, size=11)
DATO_FONT = Font(name=FONT_NAME, size=10)
INPUT_FONT = Font(name=FONT_NAME, size=10, color="0000FF")  # blu = valore proveniente dalla simulazione (non formula)
BORDO_SOTTILE = Border(bottom=Side(style="thin", color="D9D9D9"))

COLONNE_DETTAGLIO = [
    ("ID Lotto", "id_lotto", "0"),
    ("Coltura", "coltura", None),
    ("Sequenza Produttiva", "sequenza", None),
    ("Superficie (ha)", "superficie_ettari", "0.00"),
    ("Quantità Prevista", "quantita_prevista", "#,##0.0"),
    ("Quantità Effettiva", "quantita_effettiva", "#,##0.0"),
    ("Unità di Misura", "unita_misura", None),
    ("Giorno Arrivo", "giorno_arrivo", "0.0"),
    ("Inizio Produzione (giorno)", "inizio_produzione", "0.0"),
    ("Fine Produzione (giorno)", "fine_produzione", "0.0"),
    ("Tempo Totale Ciclo (giorni)", "tempo_totale_giorni", "0.0"),
]


def _formatta_intestazioni(ws, n_colonne):
    for col in range(1, n_colonne + 1):
        cella = ws.cell(row=1, column=col)
        cella.fill = INTESTAZIONE_FILL
        cella.font = INTESTAZIONE_FONT
        cella.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "A2"


def _autofit_colonne(ws, larghezze):
    for i, larghezza in enumerate(larghezze, start=1):
        ws.column_dimensions[get_column_letter(i)].width = larghezza


def _crea_foglio_dettaglio(wb, df):
    ws = wb.active
    ws.title = "Dettaglio Lotti"

    for col_idx, (titolo, _, _) in enumerate(COLONNE_DETTAGLIO, start=1):
        ws.cell(row=1, column=col_idx, value=titolo)

    for riga_idx, riga in enumerate(df.itertuples(index=False), start=2):
        for col_idx, (_, campo, formato) in enumerate(COLONNE_DETTAGLIO, start=1):
            valore = getattr(riga, campo)
            cella = ws.cell(row=riga_idx, column=col_idx, value=valore)
            cella.font = DATO_FONT
            cella.border = BORDO_SOTTILE
            if formato:
                cella.number_format = formato

    ultima_riga = len(df) + 1
    ultima_colonna = len(COLONNE_DETTAGLIO)
    ws.auto_filter.ref = f"A1:{get_column_letter(ultima_colonna)}{ultima_riga}"

    _formatta_intestazioni(ws, ultima_colonna)
    _autofit_colonne(ws, [10, 12, 20, 15, 17, 17, 14, 13, 20, 20, 22])

    return ws


def _crea_foglio_riepilogo(wb, colture, risorse, config):
    ws = wb.create_sheet("Riepilogo")

    ws["A1"] = "Riepilogo Simulazione Processo Produttivo"
    ws["A1"].font = TITOLO_FONT
    ws.merge_cells("A1:E1")

    ws["A2"] = f"Orizzonte simulato: {config['durata_simulazione_giorni']} giorni"
    ws["A2"].font = Font(name=FONT_NAME, italic=True, size=10, color="666666")
    ws.merge_cells("A2:E2")

    # --- Tabella riepilogo per coltura (con formule) ---
    riga_intestazione = 4
    intestazioni = ["Coltura", "N. Lotti", "Superficie Totale (ha)", "Produzione Totale", "Tempo Medio Ciclo (giorni)"]
    for col_idx, titolo in enumerate(intestazioni, start=1):
        ws.cell(row=riga_intestazione, column=col_idx, value=titolo)

    riga = riga_intestazione + 1
    prima_riga_dati = riga
    for coltura in colture:
        ws.cell(row=riga, column=1, value=coltura).font = DATO_FONT
        ws.cell(row=riga, column=2,
                value=f"=COUNTIF('Dettaglio Lotti'!B:B,A{riga})").number_format = "0"
        ws.cell(row=riga, column=3,
                value=f"=SUMIF('Dettaglio Lotti'!B:B,A{riga},'Dettaglio Lotti'!D:D)").number_format = "0.00"
        ws.cell(row=riga, column=4,
                value=f"=SUMIF('Dettaglio Lotti'!B:B,A{riga},'Dettaglio Lotti'!F:F)").number_format = "#,##0.0"
        ws.cell(row=riga, column=5,
                value=f"=AVERAGEIF('Dettaglio Lotti'!B:B,A{riga},'Dettaglio Lotti'!K:K)").number_format = "0.0"
        for col_idx in range(1, 6):
            ws.cell(row=riga, column=col_idx).font = DATO_FONT
            ws.cell(row=riga, column=col_idx).border = BORDO_SOTTILE
        riga += 1
    ultima_riga_dati = riga - 1

    # --- Riga totale complessivo ---
    ws.cell(row=riga, column=1, value="TOTALE").font = Font(name=FONT_NAME, bold=True)
    ws.cell(row=riga, column=2,
            value=f"=SUM(B{prima_riga_dati}:B{ultima_riga_dati})").number_format = "0"
    ws.cell(row=riga, column=3,
            value=f"=SUM(C{prima_riga_dati}:C{ultima_riga_dati})").number_format = "0.00"
    ws.cell(row=riga, column=4,
            value=f"=SUM(D{prima_riga_dati}:D{ultima_riga_dati})").number_format = "#,##0.0"
    ws.cell(row=riga, column=5,
            value="=AVERAGE('Dettaglio Lotti'!K:K)").number_format = "0.0"
    for col_idx in range(1, 6):
        ws.cell(row=riga, column=col_idx).font = Font(name=FONT_NAME, bold=True)
        ws.cell(row=riga, column=col_idx).border = Border(top=Side(style="thin", color="000000"))

    _formatta_intestazioni_riepilogo(ws, riga_intestazione, 5)
    _autofit_colonne(ws, [16, 12, 20, 18, 22])

    # --- Sezione magazzino (valori provenienti dalla simulazione, non da formule) ---
    riga_magazzino = riga + 3
    ws.cell(row=riga_magazzino, column=1, value="Stato Magazzino").font = SOTTOTITOLO_FONT
    ws.merge_cells(start_row=riga_magazzino, start_column=1, end_row=riga_magazzino, end_column=2)

    ws.cell(row=riga_magazzino + 1, column=1, value="Capacità magazzino (quintali)").font = DATO_FONT
    cella_cap = ws.cell(row=riga_magazzino + 1, column=2, value=risorse["magazzino"].capacita)
    cella_cap.font = INPUT_FONT
    cella_cap.number_format = "#,##0"

    ws.cell(row=riga_magazzino + 2, column=1, value="Livello finale magazzino (quintali)").font = DATO_FONT
    cella_liv = ws.cell(row=riga_magazzino + 2, column=2, value=round(risorse["magazzino"].livello, 1))
    cella_liv.font = INPUT_FONT
    cella_liv.number_format = "#,##0.0"

    ws.cell(row=riga_magazzino + 3, column=1, value="Quantità persa per mancanza di spazio").font = DATO_FONT
    cella_persa = ws.cell(row=riga_magazzino + 3, column=2,
                           value=round(risorse["magazzino"].quantita_perse_per_spazio, 1))
    cella_persa.font = INPUT_FONT
    cella_persa.number_format = "#,##0.0"

    nota = ws.cell(row=riga_magazzino + 5, column=1,
                    value="Nota: i valori in blu provengono direttamente dalla simulazione "
                          "(non sono formule). Le altre celle si aggiornano automaticamente "
                          "se modifichi i dati nel foglio 'Dettaglio Lotti'.")
    nota.font = Font(name=FONT_NAME, italic=True, size=9, color="666666")
    ws.merge_cells(start_row=riga_magazzino + 5, start_column=1, end_row=riga_magazzino + 5, end_column=5)
    ws.row_dimensions[riga_magazzino + 5].height = 30
    nota.alignment = Alignment(wrap_text=True, vertical="top")

    return ws


def _formatta_intestazioni_riepilogo(ws, riga_intestazione, n_colonne):
    for col in range(1, n_colonne + 1):
        cella = ws.cell(row=riga_intestazione, column=col)
        cella.fill = INTESTAZIONE_FILL
        cella.font = INTESTAZIONE_FONT
        cella.alignment = Alignment(horizontal="center", vertical="center")


def scrivi_report_excel(df, risorse, config, output_types, percorso_output="report_simulazione.xlsx"):
    """Crea il file Excel a partire dal DataFrame dei lotti completati.

    Ritorna il percorso del file scritto, oppure None se non ci sono dati.
    """
    if df.empty:
        return None

    wb = Workbook()
    _crea_foglio_dettaglio(wb, df)
    colture = list(output_types.keys())
    _crea_foglio_riepilogo(wb, colture, risorse, config)

    wb.save(percorso_output)
    return percorso_output
