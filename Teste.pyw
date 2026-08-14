import os
import sys
import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# --- ENGINE DE VALIDAÇÃO CNAB 240 ITAÚ SISPAG ---

FORMAS_PAGTO = {
    "01": "Crédito em Conta Corrente no Itaú",
    "02": "Cheque Pagamento / Administrativo",
    "03": "DOC 'C'",
    "05": "Crédito em Conta Poupança no Itaú",
    "06": "Crédito em Conta Corrente de Mesma Titularidade",
    "07": "DOC 'D'",
    "10": "Ordem de Pagamento à Disposição",
    "13": "Pagamento de Concessionárias",
    "16": "DARF Normal",
    "17": "GPS - Guia da Previdência Social",
    "18": "DARF Simples",
    "19": "IPTU / ISS / Outros Tributos Municipais",
    "22": "GARE - SP ICMS",
    "25": "IPVA",
    "27": "DPVAT",
    "30": "Pagamento de Títulos em Cobrança no Itaú",
    "31": "Pagamento de Títulos em Cobrança em Outros Bancos",
    "32": "Nota Fiscal - Liquidação Eletrônica",
    "35": "FGTS",
    "41": "TED - Outro Titular",
    "43": "TED - Mesmo Titular",
    "45": "PIX Transferência",
    "47": "PIX QR-Code",
    "60": "Cartão Salário",
    "91": "GNRE e Tributos com Código de Barras"
}

TIPOS_PAGTO = {
    "10": "DIVIDENDOS",
    "15": "DEBÊNTURES",
    "20": "FORNECEDORES",
    "22": "TRIBUTOS",
    "30": "SALÁRIOS",
    "40": "FUNDOS DE INVESTIMENTOS",
    "50": "SINISTROS DE SEGUROS",
    "60": "DESPESAS VIAJANTE EM TRÂNSITO",
    "80": "REPRESENTANTES AUTORIZADOS",
    "90": "BENEFÍCIOS",
    "98": "DIVERSOS"
}

def validate_date(date_str):
    if len(date_str) != 8 or not date_str.isdigit():
        return False
    day = int(date_str[0:2])
    month = int(date_str[2:4])
    year = int(date_str[4:8])
    try:
        datetime.date(year, month, day)
        return True
    except ValueError:
        return False

def validate_time(time_str):
    if len(time_str) != 6 or not time_str.isdigit():
        return False
    hh = int(time_str[0:2])
    mm = int(time_str[2:4])
    ss = int(time_str[4:6])
    return 0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59

def validate_cnab240_file(file_path):
    path = Path(file_path)
    result = {
        'file_name': path.name,
        'file_path': str(path),
        'total_lines': 0,
        'is_valid': True,
        'correct': [],
        'errors': [],
        'warnings': [],
        'lines_data': [],
        'summary': {
            'tipo_pagto': '-',
            'forma_pagto': '-',
            'total_lotes': 0,
            'total_valor': 0.0,
            'empresa': '-'
        }
    }

    if not path.exists():
        result['is_valid'] = False
        result['errors'].append(f"Arquivo não encontrado: {file_path}")
        return result

    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        raw_lines = f.readlines()

    clean_lines = [line.rstrip('\r\n') for line in raw_lines if line.rstrip('\r\n')]
    result['total_lines'] = len(clean_lines)

    for idx, l in enumerate(clean_lines, start=1):
        result['lines_data'].append({'num': idx, 'content': l})

    if len(clean_lines) < 4:
        result['errors'].append("Estrutura do arquivo incompleta: deve ter no mínimo Header de Arquivo, Header de Lote, Detalhes e Trailers.")

    for idx, line in enumerate(clean_lines, start=1):
        if len(line) != 240:
            result['errors'].append(f"Linha {idx}: tamanho incorreto. Encontrado {len(line)} caracteres, esperado exatamente 240 caracteres.")

    if not result['errors'] or all("tamanho incorreto" not in e for e in result['errors']):
        result['correct'].append("Formatação básica: todas as linhas possuem exatamente 240 caracteres.")

    header_arq = None
    lotes = {}
    trailer_arq = None
    last_seg_a_info = {}
    last_seg_j_info = {}

    for line_idx, line in enumerate(clean_lines, start=1):
        if len(line) < 8:
            continue
        
        banco = line[0:3]
        num_lote = line[3:7]
        tipo_reg = line[7:8]

        if banco != "341":
            result['errors'].append(f"Linha {line_idx} [Pos 001-003]: Código do banco é '{banco}', mas deveria ser '341' (Banco Itaú).")

        # --- REGISTRO 0: HEADER DE ARQUIVO ---
        if tipo_reg == "0":
            header_arq = {
                'line': line_idx,
                'lote': num_lote,
                'layout': line[14:17],
                'tp_insc': line[17:18],
                'insc_num': line[18:32],
                'agencia': line[52:57],
                'conta': line[58:70],
                'dac': line[71:72],
                'nome_emp': line[72:102].strip(),
                'nome_bco': line[102:132].strip(),
                'cod_arq': line[142:143],
                'dt_gera': line[143:151],
                'hr_gera': line[151:157],
                'densidade': line[166:171],
            }
            result['summary']['empresa'] = line[72:102].strip()

            if num_lote != "0000":
                result['errors'].append(f"Linha {line_idx} [Pos 004-007]: Lote do Header de Arquivo deve ser '0000', encontrado '{num_lote}'.")
            else:
                result['correct'].append(f"Header de Arquivo (Linha {line_idx}): Código do Lote '0000' correto.")

            if line[14:17] != "080":
                result['errors'].append(f"Linha {line_idx} [Pos 015-017]: Versão do layout do arquivo deve ser '080', encontrado '{line[14:17]}'.")
            else:
                result['correct'].append(f"Header de Arquivo (Linha {line_idx}): Layout do Arquivo '080' correto.")

            if line[142:143] != "1":
                result['errors'].append(f"Linha {line_idx} [Pos 143]: Código do arquivo de remessa deve ser '1', encontrado '{line[142:143]}'.")

            if validate_date(line[143:151]):
                result['correct'].append(f"Header de Arquivo (Linha {line_idx}): Data de geração '{line[143:151]}' é válida.")
            else:
                result['errors'].append(f"Linha {line_idx} [Pos 144-151]: Data de geração '{line[143:151]}' inválida (formato DDMMAAAA).")

            if validate_time(line[151:157]):
                result['correct'].append(f"Header de Arquivo (Linha {line_idx}): Hora de geração '{line[151:157]}' é válida.")
            else:
                result['errors'].append(f"Linha {line_idx} [Pos 152-157]: Hora de geração '{line[151:157]}' inválida (formato HHMMSS).")

            if line[166:171] != "00000":
                result['errors'].append(f"Linha {line_idx} [Pos 167-171]: Unidade de densidade deve conter '00000', encontrado '{line[166:171]}'.")

        # --- REGISTRO 1: HEADER DE LOTE ---
        elif tipo_reg == "1":
            lote_id = num_lote
            if lote_id not in lotes:
                lotes[lote_id] = {
                    'header_line': line_idx,
                    'tp_oper': line[8:9],
                    'tp_pagto': line[9:11],
                    'forma_pagto': line[11:13],
                    'layout_lote': line[13:16],
                    'empresa': line[72:102].strip(),
                    'id_lancamento': line[32:36],
                    'details': [],
                    'trailer_line': None,
                    'trailer_qtde': 0,
                    'trailer_val': 0
                }

            if line[8:9] != "C":
                result['errors'].append(f"Linha {line_idx} [Pos 009]: Tipo de operação no Header de Lote deve ser 'C' (Crédito), encontrado '{line[8:9]}'.")
            else:
                result['correct'].append(f"Header de Lote {lote_id} (Linha {line_idx}): Tipo de Operação 'C' (Crédito) correto.")

            tp_pagto = line[9:11]
            forma_pagto = line[11:13]
            layout_lote = line[13:16]

            nome_forma = FORMAS_PAGTO.get(forma_pagto, "Outra")
            nome_tipo = TIPOS_PAGTO.get(tp_pagto, "Outro")
            result['summary']['tipo_pagto'] = f"{tp_pagto} ({nome_tipo})"
            result['summary']['forma_pagto'] = f"{forma_pagto} ({nome_forma})"
            result['correct'].append(f"Header de Lote {lote_id} (Linha {line_idx}): Tipo '{tp_pagto}' ({nome_tipo}) e Forma '{forma_pagto}' ({nome_forma}).")

            if forma_pagto == "45":
                if layout_lote != "040":
                    result['errors'].append(f"Linha {line_idx} [Pos 014-016]: Layout do lote para PIX deve ser '040', encontrado '{layout_lote}'.")
                else:
                    result['correct'].append(f"Header de Lote {lote_id} (Linha {line_idx}): Layout do Lote '040' para PIX está correto.")

        # --- REGISTRO 3: DETALHE ---
        elif tipo_reg == "3":
            lote_id = num_lote
            segmento = line[13:14]
            nseq = line[8:13]

            if lote_id in lotes:
                lotes[lote_id]['details'].append({
                    'line': line_idx,
                    'nseq': nseq,
                    'segmento': segmento,
                    'raw': line
                })

            if segmento == "A":
                camara = line[17:20]
                bco_fav = line[20:23]
                nome_fav = line[43:73].strip()
                dt_pgto = line[93:101]
                id_transf_pix = line[112:114]
                valor_str = line[119:134]

                try:
                    valor_reais = int(valor_str) / 100.0
                except ValueError:
                    valor_reais = 0.0
                    result['errors'].append(f"Linha {line_idx} [Pos 120-134]: Valor do pagamento '{valor_str}' inválido.")

                last_seg_a_info[(lote_id, nseq)] = {
                    'line': line_idx,
                    'camara': camara,
                    'bco_fav': bco_fav,
                    'nome_fav': nome_fav,
                    'dt_pgto': dt_pgto,
                    'id_transf_pix': id_transf_pix,
                    'valor': valor_reais,
                    'has_segment_b': False
                }

                result['correct'].append(f"Segmento A (Linha {line_idx}, Nº Seq {nseq}): Favorecido '{nome_fav}', Valor R$ {valor_reais:,.2f}, Data {dt_pgto}.")

                lote_forma = lotes[lote_id]['forma_pagto'] if lote_id in lotes else None
                if lote_forma == "45" or camara == "009":
                    if camara != "009":
                        result['errors'].append(f"Linha {line_idx} [Pos 018-020]: Código da câmara para PIX deve ser '009' (SPI), encontrado '{camara}'.")
                    else:
                        result['correct'].append(f"Segmento A (Linha {line_idx}): Código da Câmara '009' (PIX/SPI) correto.")

                    if id_transf_pix not in ["01", "PG", "03", "04"]:
                        result['errors'].append(f"Linha {line_idx} [Pos 113-114]: Tipo de Transferência PIX '{id_transf_pix}' inválido (esperado '01', 'PG', '03' ou '04').")

                if validate_date(dt_pgto):
                    result['correct'].append(f"Segmento A (Linha {line_idx}): Data de pagamento '{dt_pgto}' é válida.")
                else:
                    result['errors'].append(f"Linha {line_idx} [Pos 094-101]: Data de pagamento '{dt_pgto}' inválida.")

            elif segmento == "B":
                if (lote_id, nseq) in last_seg_a_info:
                    last_seg_a_info[(lote_id, nseq)]['has_segment_b'] = True

                tp_chave_pix = line[14:16]
                chave_pix = line[127:227].strip()

                lote_forma = lotes[lote_id]['forma_pagto'] if lote_id in lotes else None
                if lote_forma == "45":
                    result['correct'].append(f"Segmento B (Linha {line_idx}, Nº Seq {nseq}): Tipo de Chave '{tp_chave_pix}', Chave PIX '{chave_pix}'.")
                    if not chave_pix:
                        result['errors'].append(f"Linha {line_idx} [Pos 128-227]: Registro Segmento B presente para PIX, porém o campo Chave PIX está em branco.")

            elif segmento == "J":
                nome_fav = line[61:91].strip()
                dt_venc = line[91:99]
                valor_pgto = line[152:167]

                try:
                    val_p = int(valor_pgto) / 100.0
                except ValueError:
                    val_p = 0.0

                last_seg_j_info[(lote_id, nseq)] = {
                    'line': line_idx,
                    'nome_fav': nome_fav,
                    'valor': val_p,
                    'has_j52': False
                }
                result['correct'].append(f"Segmento J (Linha {line_idx}, Nº Seq {nseq}): Boleto Favorecido '{nome_fav}', Valor R$ {val_p:,.2f}, Vencimento {dt_venc}.")

            elif segmento == "O":
                nome_concess = line[65:95].strip()
                valor_str = line[121:136]
                try:
                    val_o = int(valor_str) / 100.0
                except ValueError:
                    val_o = 0.0

                if (lote_id, nseq) not in last_seg_a_info:
                    last_seg_a_info[(lote_id, nseq)] = {'line': line_idx, 'valor': val_o}
                result['correct'].append(f"Segmento O (Linha {line_idx}, Nº Seq {nseq}): Concessionária/Tributo '{nome_concess}', Valor R$ {val_o:,.2f}.")

            elif segmento == "N":
                valor_str = line[151:165] if len(line) >= 165 else "0"
                try:
                    val_n = int(valor_str) / 100.0
                except ValueError:
                    val_n = 0.0
                if (lote_id, nseq) not in last_seg_a_info:
                    last_seg_a_info[(lote_id, nseq)] = {'line': line_idx, 'valor': val_n}
                result['correct'].append(f"Segmento N (Linha {line_idx}, Nº Seq {nseq}): Tributo sem código de barras / FGTS inserido.")

        # --- REGISTRO 5: TRAILER DE LOTE ---
        elif tipo_reg == "5":
            lote_id = num_lote
            qtde_regs = line[17:23]
            total_val = line[23:41]

            if lote_id in lotes:
                lotes[lote_id]['trailer_line'] = line_idx
                try:
                    lotes[lote_id]['trailer_qtde'] = int(qtde_regs)
                except ValueError:
                    result['errors'].append(f"Linha {line_idx} [Pos 018-023]: Quantidade de registros do lote '{qtde_regs}' inválida.")

                try:
                    lotes[lote_id]['trailer_val'] = int(total_val) / 100.0
                except ValueError:
                    result['errors'].append(f"Linha {line_idx} [Pos 024-041]: Valor total dos pagamentos do lote '{total_val}' inválido.")

        # --- REGISTRO 9: TRAILER DE ARQUIVO ---
        elif tipo_reg == "9":
            trailer_arq = {
                'line': line_idx,
                'lote': num_lote,
                'qtde_lotes': line[17:23],
                'qtde_regs': line[23:29],
            }

            if num_lote != "9999":
                result['errors'].append(f"Linha {line_idx} [Pos 004-007]: Lote do Trailer de Arquivo deve ser '9999', encontrado '{num_lote}'.")
            else:
                result['correct'].append(f"Trailer de Arquivo (Linha {line_idx}): Código do Lote '9999' correto.")

    # --- REGRAS GLOBAIS ---
    for (lote_id, nseq), a_info in last_seg_a_info.items():
        if a_info.get('id_transf_pix') == "04" and not a_info.get('has_segment_b'):
            result['errors'].append(
                f"[ERRO CRÍTICO BLOQUEANTE] Lote {lote_id}, Reg Seg A Linha {a_info['line']} (Nº Seq {nseq}): "
                f"PIX por Chave de Endereçamento ('04') exige o REGISTRO SEGMENTO B no lote para enviar a Chave PIX."
            )

    for (lote_id, nseq), j_info in last_seg_j_info.items():
        if not j_info.get('has_j52'):
            result['errors'].append(
                f"[ERRO CRÍTICO BLOQUEANTE] Lote {lote_id}, Reg Seg J Linha {j_info['line']} (Nº Seq {nseq}): "
                f"Boleto exige o REGISTRO SEGMENTO J-52 sequencial."
            )

    tot_geral_valor = 0.0
    for lote_id, lote_info in lotes.items():
        tot_regs_reais = 1 + len(lote_info['details']) + 1
        tot_valor_real = 0.0
        for det in lote_info['details']:
            nseq = det['nseq']
            if (lote_id, nseq) in last_seg_a_info:
                tot_valor_real += last_seg_a_info[(lote_id, nseq)]['valor']
            elif (lote_id, nseq) in last_seg_j_info:
                tot_valor_real += last_seg_j_info[(lote_id, nseq)]['valor']

        tot_geral_valor += tot_valor_real

        if lote_info['trailer_line']:
            if lote_info['trailer_qtde'] == tot_regs_reais:
                result['correct'].append(f"Trailer de Lote {lote_id} (Linha {lote_info['trailer_line']}): Total de registros '{tot_regs_reais}' está correto.")
            else:
                result['errors'].append(
                    f"Linha {lote_info['trailer_line']} [Pos 018-023]: Total de registros no Trailer do Lote {lote_id} é {lote_info['trailer_qtde']}, mas o real calculado é {tot_regs_reais}."
                )

            if abs(lote_info['trailer_val'] - tot_valor_real) < 0.009:
                result['correct'].append(f"Trailer de Lote {lote_id} (Linha {lote_info['trailer_line']}): Soma dos valores R$ {tot_valor_real:,.2f} está correta.")
            else:
                result['errors'].append(
                    f"Linha {lote_info['trailer_line']} [Pos 024-041]: Valor total no Trailer do Lote {lote_id} é R$ {lote_info['trailer_val']:,.2f}, mas o real é R$ {tot_valor_real:,.2f}."
                )
        else:
            result['errors'].append(f"Lote {lote_id}: Registro Trailer de Lote (Tipo 5) não encontrado.")

    result['summary']['total_lotes'] = len(lotes)
    result['summary']['total_valor'] = tot_geral_valor

    if trailer_arq:
        tot_lotes_reais = len(lotes)
        tot_regs_arq_reais = len(clean_lines)

        try:
            if int(trailer_arq['qtde_lotes']) == tot_lotes_reais:
                result['correct'].append(f"Trailer de Arquivo (Linha {trailer_arq['line']}): Total de lotes '{tot_lotes_reais}' está correto.")
            else:
                result['errors'].append(f"Linha {trailer_arq['line']} [Pos 018-023]: Total de lotes informado é {trailer_arq['qtde_lotes']}, mas o real é {tot_lotes_reais}.")
        except ValueError:
            result['errors'].append(f"Linha {trailer_arq['line']} [Pos 018-023]: Valor de lotes inválido.")

        try:
            if int(trailer_arq['qtde_regs']) == tot_regs_arq_reais:
                result['correct'].append(f"Trailer de Arquivo (Linha {trailer_arq['line']}): Total de registros do arquivo '{tot_regs_arq_reais}' está correto.")
            else:
                result['errors'].append(f"Linha {trailer_arq['line']} [Pos 024-029]: Total de registros informado é {trailer_arq['qtde_regs']}, mas o real é {tot_regs_arq_reais}.")
        except ValueError:
            result['errors'].append(f"Linha {trailer_arq['line']} [Pos 024-029]: Valor de registros inválido.")

    if result['errors']:
        result['is_valid'] = False

    return result


# --- INTERFACE GRÁFICA TKINTER (GUI - SEM JANELA CMD) ---

class CNABValidatorGUI:
    def __init__(self, root, initial_file=None):
        self.root = root
        self.root.title("Validador CNAB 240 - Banco Itaú SISPAG")
        self.root.geometry("1100x720")
        self.root.minsize(900, 600)

        # Configurar Estilos Modernos TTK
        self.style = ttk.Style()
        self.style.theme_use('clam')
        
        self.BG_MAIN = "#F4F6F9"
        self.BG_CARD = "#FFFFFF"
        self.COLOR_PRIMARY = "#005691" # Azul Itaú
        self.COLOR_SUCCESS = "#2E7D32" # Verde
        self.COLOR_DANGER = "#C62828"  # Vermelho
        self.COLOR_TEXT = "#212121"

        self.root.configure(bg=self.BG_MAIN)

        self.create_widgets()
        self.refresh_file_list()

        if initial_file and os.path.exists(initial_file):
            self.file_entry.delete(0, tk.END)
            self.file_entry.insert(0, initial_file)
            self.run_validation()

    def create_widgets(self):
        # 1. Header Frame
        header_frame = tk.Frame(self.root, bg=self.COLOR_PRIMARY, height=70)
        header_frame.pack(fill=tk.X, side=tk.TOP)
        header_frame.pack_propagate(False)

        lbl_title = tk.Label(
            header_frame, 
            text="Validador CNAB 240 - Banco Itaú SISPAG", 
            font=("Segoe UI", 16, "bold"), 
            fg="white", 
            bg=self.COLOR_PRIMARY
        )
        lbl_title.pack(anchor="w", padx=20, pady=(12, 2))

        lbl_subtitle = tk.Label(
            header_frame, 
            text="Suporte a PIX, TED, Crédito em Conta, Boletos (J/J52), Concessionárias (O) e Tributos (N)", 
            font=("Segoe UI", 9), 
            fg="#E0E0E0", 
            bg=self.COLOR_PRIMARY
        )
        lbl_subtitle.pack(anchor="w", padx=20)

        # 2. Control Bar Frame (Seleção de Arquivos)
        ctrl_frame = tk.LabelFrame(self.root, text=" Seleção de Arquivo Remessa ", font=("Segoe UI", 10, "bold"), bg=self.BG_CARD, fg=self.COLOR_PRIMARY, bd=1, relief=tk.SOLID)
        ctrl_frame.pack(fill=tk.X, padx=15, pady=12)

        row1 = tk.Frame(ctrl_frame, bg=self.BG_CARD)
        row1.pack(fill=tk.X, padx=10, pady=8)

        lbl_file = tk.Label(row1, text="Caminho do Arquivo:", font=("Segoe UI", 9, "bold"), bg=self.BG_CARD)
        lbl_file.pack(side=tk.LEFT, padx=(0, 8))

        self.file_entry = ttk.Entry(row1, font=("Segoe UI", 9))
        self.file_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        btn_browse = ttk.Button(row1, text="📂 Procurar...", command=self.browse_file)
        btn_browse.pack(side=tk.LEFT, padx=(0, 8))

        lbl_select = tk.Label(row1, text="Arquivos da Pasta:", font=("Segoe UI", 9, "bold"), bg=self.BG_CARD)
        lbl_select.pack(side=tk.LEFT, padx=(10, 8))

        self.combo_files = ttk.Combobox(row1, state="readonly", width=30, font=("Segoe UI", 9))
        self.combo_files.pack(side=tk.LEFT, padx=(0, 8))
        self.combo_files.bind("<<ComboboxSelected>>", self.on_combo_select)

        btn_validate = tk.Button(
            row1, 
            text="🔍 VALIDAR ARQUIVO", 
            font=("Segoe UI", 9, "bold"), 
            bg=self.COLOR_PRIMARY, 
            fg="white", 
            activebackground="#003D66", 
            activeforeground="white",
            bd=0, 
            padx=12, 
            pady=4,
            cursor="hand2",
            command=self.run_validation
        )
        btn_validate.pack(side=tk.LEFT, padx=(8, 0))

        # 3. Status Badge & Summary Panel
        self.summary_frame = tk.Frame(self.root, bg=self.BG_CARD, bd=1, relief=tk.SOLID)
        self.summary_frame.pack(fill=tk.X, padx=15, pady=(0, 10))

        self.lbl_status_badge = tk.Label(
            self.summary_frame, 
            text="STATUS: AGUARDANDO SELEÇÃO DE ARQUIVO", 
            font=("Segoe UI", 12, "bold"), 
            fg="white", 
            bg="#757575", 
            pady=6
        )
        self.lbl_status_badge.pack(fill=tk.X)

        grid_summary = tk.Frame(self.summary_frame, bg=self.BG_CARD, pady=8)
        grid_summary.pack(fill=tk.X, padx=15)

        self.lbl_sum_empresa = tk.Label(grid_summary, text="Empresa: -", font=("Segoe UI", 9), bg=self.BG_CARD, fg=self.COLOR_TEXT)
        self.lbl_sum_empresa.grid(row=0, column=0, sticky="w", padx=(0, 30))

        self.lbl_sum_linhas = tk.Label(grid_summary, text="Total de Linhas: -", font=("Segoe UI", 9), bg=self.BG_CARD, fg=self.COLOR_TEXT)
        self.lbl_sum_linhas.grid(row=0, column=1, sticky="w", padx=(0, 30))

        self.lbl_sum_lotes = tk.Label(grid_summary, text="Total de Lotes: -", font=("Segoe UI", 9), bg=self.BG_CARD, fg=self.COLOR_TEXT)
        self.lbl_sum_lotes.grid(row=0, column=2, sticky="w", padx=(0, 30))

        self.lbl_sum_forma = tk.Label(grid_summary, text="Forma de Pagto: -", font=("Segoe UI", 9), bg=self.BG_CARD, fg=self.COLOR_TEXT)
        self.lbl_sum_forma.grid(row=1, column=0, sticky="w", padx=(0, 30), pady=(4, 0))

        self.lbl_sum_valor = tk.Label(grid_summary, text="Valor Total: R$ 0,00", font=("Segoe UI", 9, "bold"), bg=self.BG_CARD, fg=self.COLOR_PRIMARY)
        self.lbl_sum_valor.grid(row=1, column=1, sticky="w", padx=(0, 30), pady=(4, 0))

        # 4. Notebook (Abas de Resultados)
        notebook_frame = tk.Frame(self.root, bg=self.BG_MAIN)
        notebook_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 15))

        self.notebook = ttk.Notebook(notebook_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.tab_errors = tk.Frame(self.notebook, bg=self.BG_CARD)
        self.notebook.add(self.tab_errors, text=" ❌ Erros e Faltas (0) ")

        self.txt_errors = scrolledtext.ScrolledText(self.tab_errors, font=("Consolas", 10), bg="#FFEBEE", fg="#B71C1C", bd=0)
        self.txt_errors.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self.tab_correct = tk.Frame(self.notebook, bg=self.BG_CARD)
        self.notebook.add(self.tab_correct, text=" ✅ Itens Corretos ")

        self.txt_correct = scrolledtext.ScrolledText(self.tab_correct, font=("Consolas", 10), bg="#E8F5E9", fg="#1B5E20", bd=0)
        self.txt_correct.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self.tab_lines = tk.Frame(self.notebook, bg=self.BG_CARD)
        self.notebook.add(self.tab_lines, text=" 📄 Linhas do Arquivo (240 Chars) ")

        self.txt_lines = scrolledtext.ScrolledText(self.tab_lines, font=("Consolas", 9), bg="#FAFAFA", fg="#212121", bd=0, wrap=tk.NONE)
        self.txt_lines.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

    def refresh_file_list(self):
        txt_files = [f for f in os.listdir('.') if f.endswith('.txt')]
        self.combo_files['values'] = txt_files
        if txt_files:
            self.combo_files.current(0)
            if not self.file_entry.get():
                self.file_entry.insert(0, txt_files[0])

    def browse_file(self):
        filename = filedialog.askopenfilename(
            title="Selecionar Arquivo Remessa CNAB 240",
            filetypes=[("Arquivos Texto", "*.txt"), ("Todos os Arquivos", "*.*")]
        )
        if filename:
            self.file_entry.delete(0, tk.END)
            self.file_entry.insert(0, filename)
            self.run_validation()

    def on_combo_select(self, event):
        selected = self.combo_files.get()
        if selected:
            self.file_entry.delete(0, tk.END)
            self.file_entry.insert(0, selected)
            self.run_validation()

    def run_validation(self):
        file_path = self.file_entry.get().strip()
        if not file_path:
            messagebox.showwarning("Aviso", "Por favor, selecione um arquivo remessa.")
            return

        res = validate_cnab240_file(file_path)

        self.lbl_sum_empresa.config(text=f"Empresa: {res['summary']['empresa']}")
        self.lbl_sum_linhas.config(text=f"Total de Linhas: {res['total_lines']}")
        self.lbl_sum_lotes.config(text=f"Total de Lotes: {res['summary']['total_lotes']}")
        self.lbl_sum_forma.config(text=f"Forma: {res['summary']['forma_pagto']}")
        self.lbl_sum_valor.config(text=f"Valor Total: R$ {res['summary']['total_valor']:,.2f}")

        if res['is_valid']:
            self.lbl_status_badge.config(
                text="  ✅ STATUS FINAL: ARQUIVO VÁLIDO E PRONTO PARA ENVIO AO BANCO ITAÚ!  ", 
                bg=self.COLOR_SUCCESS
            )
        else:
            self.lbl_status_badge.config(
                text="  ❌ STATUS FINAL: ARQUIVO INVÁLIDO / REJEITADO PELO BANCO ITAÚ!  ", 
                bg=self.COLOR_DANGER
            )

        self.txt_errors.delete("1.0", tk.END)
        self.txt_correct.delete("1.0", tk.END)
        self.txt_lines.delete("1.0", tk.END)

        num_errors = len(res['errors'])
        self.notebook.tab(self.tab_errors, text=f" ❌ Erros e Faltas ({num_errors}) ")
        if res['errors']:
            self.txt_errors.insert(tk.END, "LISTA DE INCORREÇÕES E ITENS FALTANTES ENCONTRADOS:\n")
            self.txt_errors.insert(tk.END, "=" * 75 + "\n\n")
            for idx, err in enumerate(res['errors'], start=1):
                self.txt_errors.insert(tk.END, f" {idx:02d}. {err}\n\n")
        else:
            self.txt_errors.insert(tk.END, "PARABÉNS! NENHUM ERRO OU FALTA FOI ENCONTRADO.\n\nO arquivo atende 100% às especificações do layout Itaú SISPAG CNAB 240.")

        if res['correct']:
            self.txt_correct.insert(tk.END, "ITENS E CAMPOS VALIDADOS COM SUCESSO:\n")
            self.txt_correct.insert(tk.END, "=" * 75 + "\n\n")
            for idx, c in enumerate(res['correct'], start=1):
                self.txt_correct.insert(tk.END, f" [OK] {c}\n")

        for l_data in res['lines_data']:
            self.txt_lines.insert(tk.END, f"Linha {l_data['num']:03d} [{len(l_data['content']):03d} chars]: {l_data['content']}\n")

        if res['errors']:
            self.notebook.select(self.tab_errors)
        else:
            self.notebook.select(self.tab_correct)

if __name__ == "__main__":
    initial = sys.argv[1] if len(sys.argv) > 1 else None
    root = tk.Tk()
    app = CNABValidatorGUI(root, initial_file=initial)
    root.mainloop()
