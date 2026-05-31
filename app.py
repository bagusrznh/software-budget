import webbrowser
import re
from threading import Timer
from flask import Flask, render_template, request, redirect, flash, session
from supabase import create_client, Client

app = Flask(__name__)
app.secret_key = "kunci_rahasia_tunas_rental"

# ==========================================
# HUBUNGKAN KE SUPABASE (Pastikan URL & KEY Asli Anda)
# ==========================================
SUPABASE_URL = "https://yfhqhctcuparsahsgltr.supabase.co"
SUPABASE_KEY = "sb_publishable_1bMSj6oL_FUDp2l1GrLBNg_7p9OiNaX"
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

@app.before_request
def require_login():
    allowed_routes = ['login', 'static']
    if request.endpoint not in allowed_routes and 'user' not in session: return redirect('/login')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            res = supabase.table('users_tunas').select('*').eq('username', request.form.get('username')).eq('password', request.form.get('password')).execute()
            if res.data: session['user'], session['role'] = res.data[0]['username'], res.data[0]['role']; return redirect('/')
            else: flash("Username atau Password salah!")
        except Exception as e: flash("Error: Pastikan tabel users_tunas sudah dibuat di Supabase!")
    return render_template('login.html')

@app.route('/logout')
def logout(): session.clear(); return redirect('/login')

def parse_nama_part(raw_name):
    n = raw_name.upper()
    if 'KOPLING' in n: return "GANTI KOPLING", "BERKALA"
    if 'SHOCK' in n and 'DEPAN' in n: return "GANTI SHOCK BREAKER DEPAN", "ADHOC"
    if 'SHOCK' in n and 'BELAKANG' in n: return "GANTI SHOCK BREAKER BELAKANG", "ADHOC"
    if 'BEARING' in n and 'DEPAN' in n: return "GANTI BEARING RODA DEPAN", "ADHOC"
    if 'BEARING' in n and 'BELAKANG' in n: return "GANTI BEARING RODA BELAKANG", "ADHOC"
    if 'SERVIS AC' in n: return "BIAYA SERVIS AC", "ADHOC"
    if 'AKI' in n or ('ACCU' in n and 'AIR' not in n): return "GANTI AKI", "ADHOC"
    if 'SPOORING' in n: return "SPOORING", "ADHOC"
    if 'BALANCING' in n: return "BALANCING", "ADHOC"
    if 'PEGAS DAUN' in n: return "PEGAS DAUN", "ADHOC"
    if 'KINGPIN' in n: return "KINGPIN", "ADHOC"
    if 'STEERING RACK' in n: return "STEERING RACK", "ADHOC"
    if 'OLI MESIN' in n: return "OLI MESIN GENUINE", "BERKALA"
    if 'GASKET' in n: return "GASKETOLI", "BERKALA"
    if 'OIL FILTER' in n: return "OIL FILTER", "BERKALA"
    if 'FUEL' in n: return "FUELFILTER", "BERKALA"
    if 'BUSI' in n: return "BUSI", "BERKALA"
    if 'AIR CLEANER' in n or 'AIRCLEANER' in n: return "AIRCLEANER", "BERKALA"
    if 'FILTER AC' in n: return "FILTER AC", "BERKALA"
    if 'AIR ACCU' in n: return "AIR ACCU", "BERKALA"
    if 'RADIATOR COOLANT' in n: return "RADIATOR COOLANT", "BERKALA"
    if 'MINYAK REM' in n: return "MINYAK REM", "BERKALA"
    if 'OLI MANUAL' in n: return "OLI MANUAL", "BERKALA"
    if 'OLI MATIC' in n: return "OLI MATIC", "BERKALA"
    if 'GARDAN' in n or 'DIFERENTIAL' in n: return "OLI GARDAN & DIFERENTIAL", "BERKALA"
    if 'KAMPAS REM DEPAN' in n: return "KAMPAS REM DEPAN", "BERKALA"
    if 'KAMPAS REM BELAKANG' in n: return "KAMPAS REM BELAKANG", "BERKALA"
    if 'FAN BELT' in n: return "FAN BELT", "BERKALA"
    if 'POWER STEERING' in n: return "OLI POWER STEERING", "BERKALA"
    if 'MOTOR FAN' in n: return "GANTI MOTOR FAN", "BERKALA"
    if re.search(r'\d{4,}', n):
        if 'SERVIS' in n or 'JASA' in n: return n, "PAKET_JASA"
        if 'PART' in n: return n, "PAKET_PART"
    return n, "BERKALA"

def generate_matriks_baku(km_start_global=0, margin_wilayah=0, margin_customer=0):
    res_mobil = supabase.table('kendaraan').select('*').order('brand', desc=False).execute().data
    res_aturan = supabase.table('aturan_servis').select('*').execute().data
    aturan_dict = {a['id_aturan']: a for a in res_aturan}
    res_parts = supabase.table('harga_dan_qty_item').select('*').execute().data
    res_master = supabase.table('master_item_pekerjaan').select('*').execute().data
    master_dict = {m['id_item']: m for m in res_master}
    res_ban = supabase.table('harga_ban').select('*').execute().data
    ban_dict = {(b['ukuran_ban'], b['merk_ban']): b['harga'] for b in res_ban}
    try: res_jenis = supabase.table('master_jenis_kendaraan').select('*').execute().data; pengali_ban_default = {j['jenis_kendaraan']: j['qty_ban_per_20k'] for j in res_jenis}
    except Exception: pengali_ban_default = {"MPV": 2, "LISTRIK": 3, "COMERCIAL": 3, "TRUCK 4": 2, "TRUCK 6": 3, "TRUCK 10": 5}

    parts_by_mobil = {}
    for p in res_parts: parts_by_mobil.setdefault(p['id_kendaraan'], []).append(p)
    matriks_data, milestones = [], [6, 12, 18, 24, 30, 36, 42, 48, 54, 60]

    for m in res_mobil:
        id_m = m.get('id_kendaraan')
        aturan = aturan_dict.get(m.get('id_aturan_servis'), {"batas_km_jasa": 0, "batas_km_part": 0, "batas_bulan": 0, "nama_aturan": "-"})
        harga_ban = ban_dict.get((m.get('kode_ban', ''), m.get('merk_oem', '')), 0)
        qty_ban = pengali_ban_default.get(m.get('jenis_kendaraan', 'MPV'), 2)
        my_parts = parts_by_mobil.get(id_m, [])

        transmisi_list, m_matic, m_manual = [], m.get('matic', '').strip().upper(), m.get('manual', '').strip().upper()
        if m_matic and m_matic not in ['TIDAK ADA TIPE', 'TIDAK ADA', '-', '']: transmisi_list.append(('MATIC', 'A/T'))
        if m_manual and m_manual not in ['TIDAK ADA TIPE', 'TIDAK ADA', '-', '']: transmisi_list.append(('MANUAL', 'M/T'))
        if not transmisi_list: transmisi_list.append(('UNKNOWN', '-'))

        for trans_type, trans_name in transmisi_list:
            row_data = {"brand": m.get('brand', ''), "model": m.get('model', ''), "desc": m.get('description', ''), "tipe": m.get('tipe', ''), "tahun": m.get('tahun_kendaraan', ''), "cc": m.get('cc', ''), "bakar": m.get('bahan_bakar', ''), "transmisi": trans_name, "trans_type": trans_type}
            if not my_parts:
                for ms in milestones: row_data[f"bln_{ms}"] = 0
                matriks_data.append(row_data); continue
            
            biaya_per_ms = {ms: 0 for ms in milestones}
            for ms in milestones:
                odo_saat_ini = km_start_global + ((ms / 12) * 20000)
                odo_sebelumnya = km_start_global + (((ms - 6) / 12) * 20000)
                if int(odo_sebelumnya // 20000) < int(odo_saat_ini // 20000) and odo_saat_ini > km_start_global: biaya_per_ms[ms] += qty_ban * harga_ban

            for p in my_parts:
                nama_jobs, kategori_item = master_dict.get(p['id_item'], {}).get('nama_jobs', 'Unknown'), master_dict.get(p['id_item'], {}).get('kategori_item', '')
                qty_input, harga_input = p.get('jumlah_qty') or 0, p.get('harga_satuan') or 0
                base_name, category = parse_nama_part(nama_jobs)
                
                if trans_type == 'MATIC' and ('KOPLING' in base_name or 'OLI MANUAL' in base_name): continue
                if trans_type == 'MANUAL' and 'OLI MATIC' in base_name: continue

                occurrences = []
                if category in ['PAKET_JASA', 'PAKET_PART']:
                    target_match = re.search(r'\d+', nama_jobs)
                    if target_match:
                        base = int(target_match.group())
                        while base <= km_start_global + 100000:
                            if base > km_start_global: occurrences.append(base)
                            base += 100000
                else:
                    interval = p.get('interval_custom') or 10000
                    if interval > 0:
                        for i in range(int((km_start_global // interval) + 1), int((km_start_global + 100000) // interval) + 1): occurrences.append(i * interval)

                for km_occ in occurrences:
                    bucket = next((ms for ms in milestones if ms >= ((km_occ - km_start_global) / 20000) * 12), None)
                    if bucket:
                        bulan_occ = ((km_occ - km_start_global) / 100000) * 60
                        is_free = False
                        if p.get('kategori_part_custom', 'REGULER') == 'REGULER':
                            if kategori_item == 'JASA' and bulan_occ <= aturan.get('batas_bulan',0) and km_occ <= aturan.get('batas_km_jasa',0): is_free = True
                            elif kategori_item == 'PART' and bulan_occ <= aturan.get('batas_bulan',0) and km_occ <= aturan.get('batas_km_part',0): is_free = True
                        if not is_free: biaya_per_ms[bucket] += qty_input * harga_input

            cum = 0
            for ms in milestones:
                cum += biaya_per_ms[ms]
                row_data[f"bln_{ms}"] = int(cum * 1.10 * (1 + margin_wilayah/100.0 + margin_customer/100.0)) if cum > 0 else 0
            matriks_data.append(row_data)
            
    return matriks_data

def generate_kalkulator(id_kendaraan, tenor_bulan, km_input, km_start=0, transmisi='MATIC'):
    mobil = supabase.table('kendaraan').select('*').eq('id_kendaraan', id_kendaraan).execute().data[0]
    res_aturan = supabase.table('aturan_servis').select('*').eq('id_aturan', mobil.get('id_aturan_servis')).execute().data
    aturan = res_aturan[0] if res_aturan else {"batas_km_jasa": 0, "batas_km_part": 0, "batas_bulan": 0, "nama_aturan": "TIDAK ADA PROGRAM FREE SERVIS"}
    daftar_pilihan_ban = supabase.table('harga_ban').select('*').eq('ukuran_ban', mobil.get('kode_ban', '')).execute().data
    
    try: res_jenis = supabase.table('master_jenis_kendaraan').select('*').execute().data; pengali_ban_default = {j['jenis_kendaraan']: j['qty_ban_per_20k'] for j in res_jenis}
    except Exception: pengali_ban_default = {"MPV": 2, "LISTRIK": 3, "COMERCIAL": 3, "TRUCK 4": 2, "TRUCK 6": 3, "TRUCK 10": 5}
    qty_ban_pengali = pengali_ban_default.get(mobil.get('jenis_kendaraan', 'MPV'), 2)
    
    res_parts = supabase.table('harga_dan_qty_item').select('*').eq('id_kendaraan', id_kendaraan).execute().data
    part_dict = {p['id_item']: p for p in res_parts}
    res_master = supabase.table('master_item_pekerjaan').select('*').order('id_item', desc=False).execute().data
    
    km_standar = int((tenor_bulan / 12) * 20000)
    km_terpakai = max(km_input, km_standar)
    km_akhir = km_start + km_terpakai
    
    km_per_month = km_terpakai / tenor_bulan if tenor_bulan > 0 else 0
    km_y1, km_y2, km_y3, km_y4, km_y5 = km_start + (km_per_month * 12), km_start + (km_per_month * 24), km_start + (km_per_month * 36), km_start + (km_per_month * 48), km_start + (km_per_month * 60)
    
    # MEMBUAT MILESTONE DINAMIS HINGGA KM_AKHIR YANG DICAPAI (Contoh: 270rb KM)
    km_akhir_rounded = ((int(km_akhir) // 5000) * 5000) + (5000 if int(km_akhir) % 5000 > 0 else 0)
    if km_akhir_rounded < 5000: km_akhir_rounded = 5000
    detail_milestones = list(range(5000, km_akhir_rounded + 1, 5000))

    urutan_berkala = ["OLI MESIN GENUINE", "GASKETOLI", "OIL FILTER", "FUELFILTER", "BUSI", "AIRCLEANER", "FILTER AC", "AIR ACCU", "RADIATOR COOLANT", "MINYAK REM", "OLI MANUAL", "OLI MATIC", "OLI GARDAN & DIFERENTIAL", "GANTI KOPLING", "KAMPAS REM DEPAN", "KAMPAS REM BELAKANG", "FAN BELT", "OLI POWER STEERING", "GANTI MOTOR FAN"]
    urutan_adhoc = ["GANTI SHOCK BREAKER DEPAN", "GANTI SHOCK BREAKER BELAKANG", "GANTI BEARING RODA DEPAN", "GANTI BEARING RODA BELAKANG", "BIAYA SERVIS AC", "GANTI AKI", "SPOORING", "BALANCING", "PEGAS DAUN", "KINGPIN", "STEERING RACK"]
    
    merged_berkala = {k: {"nama": k, "interval": "-", "harga_satuan": 0, "q_y1": 0, "q_y2": 0, "q_y3": 0, "q_y4": 0, "q_y5": 0, "qty_sistem": 0, "detail_qty": {ms: 0 for ms in detail_milestones}} for k in urutan_berkala}
    merged_adhoc = {k: {"nama": k, "interval": "-", "harga_satuan": 0, "q_y1": 0, "q_y2": 0, "q_y3": 0, "q_y4": 0, "q_y5": 0, "qty_sistem": 0, "detail_qty": {ms: 0 for ms in detail_milestones}} for k in urutan_adhoc}
    rincian_paket_jasa, rincian_paket_part = [], []
    
    for m in res_master:
        p = part_dict.get(m['id_item'])
        if not p: continue 
        
        nama_jobs, kategori_item = m['nama_jobs'], m['kategori_item']
        base_name, category = parse_nama_part(nama_jobs)
        if transmisi == 'MATIC' and ('KOPLING' in base_name or 'OLI MANUAL' in base_name): continue
        if transmisi == 'MANUAL' and 'OLI MATIC' in base_name: continue
        interval = p['interval_custom'] if (p and p.get('interval_custom')) else m.get('interval_km', 10000)
        qty_input, harga_input = p['jumlah_qty'] if p else 0, p['harga_satuan'] if p else 0
        kategori_part = p['kategori_part_custom'] if (p and p.get('kategori_part_custom')) else m.get('kategori_part', 'REGULER')
        
        q_y1 = q_y2 = q_y3 = q_y4 = q_y5 = 0
        detail_qty_temp = {ms: 0 for ms in detail_milestones}
        total_cost_per_repl = harga_input * qty_input
        
        occurrences = []
        if category in ['PAKET_JASA', 'PAKET_PART']:
            target_match = re.search(r'\d+', nama_jobs)
            if target_match:
                base = int(target_match.group())
                while base <= km_akhir:
                    if base > km_start: occurrences.append(base)
                    base += 100000
        else:
            if interval > 0:
                for i in range(int((km_start // interval) + 1), int(km_akhir // interval) + 1): occurrences.append(i * interval)
                
        for km_occ in occurrences:
            persentase_km = (km_occ - km_start) / km_terpakai if km_terpakai > 0 else 0
            is_free = False
            if kategori_part == 'REGULER':
                if kategori_item == 'JASA' and (persentase_km * tenor_bulan) <= aturan.get('batas_bulan',0) and km_occ <= aturan.get('batas_km_jasa',0): is_free = True
                elif kategori_item == 'PART' and (persentase_km * tenor_bulan) <= aturan.get('batas_bulan',0) and km_occ <= aturan.get('batas_km_part',0): is_free = True
            
            if not is_free:
                if km_occ <= km_y1: q_y1 += 1
                elif km_occ <= km_y2: q_y2 += 1
                elif km_occ <= km_y3: q_y3 += 1
                elif km_occ <= km_y4: q_y4 += 1
                elif km_occ <= km_y5: q_y5 += 1
                
                if km_occ in detail_qty_temp: detail_qty_temp[km_occ] += 1
                elif km_occ <= km_akhir: 
                    closest_ms = min(detail_milestones, key=lambda x: abs(x - km_occ))
                    detail_qty_temp[closest_ms] += 1
                
        sys_total_occ = q_y1 + q_y2 + q_y3 + q_y4 + q_y5
        row_data = {"nama": nama_jobs, "interval": interval, "harga_satuan": total_cost_per_repl, "q_y1": q_y1, "q_y2": q_y2, "q_y3": q_y3, "q_y4": q_y4, "q_y5": q_y5, "qty_sistem": sys_total_occ, "detail_qty": detail_qty_temp}
        
        if category == 'PAKET_JASA': rincian_paket_jasa.append(row_data)
        elif category == 'PAKET_PART': rincian_paket_part.append(row_data)
        elif category == 'BERKALA':
            if base_name not in merged_berkala: merged_berkala[base_name] = {"nama": base_name, "interval": interval, "harga_satuan": 0, "q_y1":0, "q_y2":0, "q_y3":0, "q_y4":0, "q_y5":0, "qty_sistem":0, "detail_qty": {ms: 0 for ms in detail_milestones}}
            merged_berkala[base_name]['harga_satuan'] += total_cost_per_repl
            merged_berkala[base_name]['interval'] = interval
            merged_berkala[base_name]['q_y1'] = max(merged_berkala[base_name]['q_y1'], q_y1)
            merged_berkala[base_name]['q_y2'] = max(merged_berkala[base_name]['q_y2'], q_y2)
            merged_berkala[base_name]['q_y3'] = max(merged_berkala[base_name]['q_y3'], q_y3)
            merged_berkala[base_name]['q_y4'] = max(merged_berkala[base_name]['q_y4'], q_y4)
            merged_berkala[base_name]['q_y5'] = max(merged_berkala[base_name]['q_y5'], q_y5)
            for ms in detail_milestones: merged_berkala[base_name]['detail_qty'][ms] = max(merged_berkala[base_name]['detail_qty'][ms], detail_qty_temp[ms])
        elif category == 'ADHOC':
            if base_name not in merged_adhoc: merged_adhoc[base_name] = {"nama": base_name, "interval": interval, "harga_satuan": 0, "q_y1":0, "q_y2":0, "q_y3":0, "q_y4":0, "q_y5":0, "qty_sistem":0, "detail_qty": {ms: 0 for ms in detail_milestones}}
            merged_adhoc[base_name]['harga_satuan'] += total_cost_per_repl
            merged_adhoc[base_name]['interval'] = interval
            merged_adhoc[base_name]['q_y1'] = max(merged_adhoc[base_name]['q_y1'], q_y1)
            merged_adhoc[base_name]['q_y2'] = max(merged_adhoc[base_name]['q_y2'], q_y2)
            merged_adhoc[base_name]['q_y3'] = max(merged_adhoc[base_name]['q_y3'], q_y3)
            merged_adhoc[base_name]['q_y4'] = max(merged_adhoc[base_name]['q_y4'], q_y4)
            merged_adhoc[base_name]['q_y5'] = max(merged_adhoc[base_name]['q_y5'], q_y5)
            for ms in detail_milestones: merged_adhoc[base_name]['detail_qty'][ms] = max(merged_adhoc[base_name]['detail_qty'][ms], detail_qty_temp[ms])
            
    for k in merged_berkala: merged_berkala[k]['qty_sistem'] = sum([merged_berkala[k]['q_y1'], merged_berkala[k]['q_y2'], merged_berkala[k]['q_y3'], merged_berkala[k]['q_y4'], merged_berkala[k]['q_y5']])
    for k in merged_adhoc: merged_adhoc[k]['qty_sistem'] = sum([merged_adhoc[k]['q_y1'], merged_adhoc[k]['q_y2'], merged_adhoc[k]['q_y3'], merged_adhoc[k]['q_y4'], merged_adhoc[k]['q_y5']])
    hasil_reguler = [v for v in merged_berkala.values() if v['interval'] != "-"]
    hasil_adhoc = [v for v in merged_adhoc.values() if v['interval'] != "-"]
    
    ban_q_y1 = ban_q_y2 = ban_q_y3 = ban_q_y4 = ban_q_y5 = 0
    ban_detail = {ms: 0 for ms in detail_milestones}
    if km_akhir >= 20000:
        for km_occ in range(20000, km_akhir + 1, 20000):
            if km_occ > km_start:
                if km_occ <= km_y1: ban_q_y1 += qty_ban_pengali
                elif km_occ <= km_y2: ban_q_y2 += qty_ban_pengali
                elif km_occ <= km_y3: ban_q_y3 += qty_ban_pengali
                elif km_occ <= km_y4: ban_q_y4 += qty_ban_pengali
                elif km_occ <= km_y5: ban_q_y5 += qty_ban_pengali
                if km_occ in ban_detail: ban_detail[km_occ] += qty_ban_pengali
                
    rincian_ban = {"q_y1": ban_q_y1, "q_y2": ban_q_y2, "q_y3": ban_q_y3, "q_y4": ban_q_y4, "q_y5": ban_q_y5, "qty_sistem": ban_q_y1 + ban_q_y2 + ban_q_y3 + ban_q_y4 + ban_q_y5, "detail_qty": ban_detail}
    return {"mobil": mobil, "aturan": aturan, "paket_jasa": rincian_paket_jasa, "paket_part": rincian_paket_part, "reguler": hasil_reguler, "adhoc": hasil_adhoc, "ban": rincian_ban, "pilihan_ban": daftar_pilihan_ban, "km_terpakai": km_terpakai, "km_standar": km_standar, "detail_milestones": detail_milestones}

# ROUTING STANDAR LAINNYA
@app.route('/')
def index():
    res_aturan = supabase.table('aturan_servis').select('*').order('id_aturan', desc=False).execute().data
    aturan_dict = {a['id_aturan']: a['nama_aturan'] for a in res_aturan}
    data_kendaraan = supabase.table('kendaraan').select('*').order('brand', desc=False).execute().data
    for u in data_kendaraan: u['nama_aturan'] = aturan_dict.get(u.get('id_aturan_servis'), '-')
    daftar_brand_unik = sorted(list(set(u.get('brand', '') for u in data_kendaraan if u.get('brand'))))

    data_ban = supabase.table('harga_ban').select('*').execute().data
    ukuran_set = sorted(list(set(b.get('ukuran_ban', '') for b in data_ban if b.get('ukuran_ban'))))
    merk_set = sorted(list(set(b.get('merk_ban', '') for b in data_ban if b.get('merk_ban'))))
    matriks_ban = {u: {m: None for m in merk_set} for u in ukuran_set}
    for b in data_ban:
        if b.get('ukuran_ban') in matriks_ban and b.get('merk_ban') in matriks_ban[b['ukuran_ban']]: matriks_ban[b['ukuran_ban']][b['merk_ban']] = b

    id_kalkulator = request.args.get('id_kalkulator', type=int)
    tenor, km = request.args.get('tenor', default=60, type=int), request.args.get('km', default=100000, type=int)
    used_car_checked = request.args.get('used_car_checked') == 'on'
    km_start = request.args.get('km_start', default=0, type=int) if used_car_checked else 0
    transmisi_pilih = request.args.get('transmisi', 'MATIC')

    hasil_kalkulator = generate_kalkulator(id_kalkulator, tenor, km, km_start, transmisi_pilih) if id_kalkulator else None
    
    daftar_wilayah, daftar_customer, daftar_master_item, daftar_users, daftar_jenis_kendaraan = [], [], [], [], []
    try:
        daftar_wilayah = supabase.table('master_wilayah').select('*').order('id_wilayah', desc=False).execute().data
        daftar_customer = supabase.table('master_customer').select('*').order('id_customer', desc=False).execute().data
        daftar_master_item = supabase.table('master_item_pekerjaan').select('*').order('nama_jobs', desc=False).execute().data
        daftar_jenis_kendaraan = supabase.table('master_jenis_kendaraan').select('*').order('id_jenis', desc=False).execute().data
        if session.get('role') == 'admin': daftar_users = supabase.table('users_tunas').select('*').execute().data
    except Exception: pass
        
    id_wilayah, id_customer = request.args.get('id_wilayah', type=int), request.args.get('id_customer', type=int)
    margin_wilayah = next((w['margin_persen'] for w in daftar_wilayah if w['id_wilayah'] == id_wilayah), 0) if id_wilayah else 0
    margin_customer = next((c['margin_persen'] for c in daftar_customer if c['id_customer'] == id_customer), 0) if id_customer else 0

    matriks_baku = generate_matriks_baku(km_start_global=km_start, margin_wilayah=margin_wilayah, margin_customer=margin_customer)

    return render_template('dashboard.html', daftar_kendaraan=data_kendaraan, daftar_brand=daftar_brand_unik, matriks_ban=matriks_ban, ukuran_set=ukuran_set, merk_set=merk_set, matriks_baku=matriks_baku, hasil_kalkulator=hasil_kalkulator, id_kalkulator=id_kalkulator, tenor=tenor, km=km, km_start=km_start, used_car_checked=used_car_checked, transmisi_pilih=transmisi_pilih, daftar_aturan=res_aturan, daftar_users=daftar_users, daftar_wilayah=daftar_wilayah, daftar_customer=daftar_customer, daftar_master_item=daftar_master_item, id_wilayah=id_wilayah, id_customer=id_customer, daftar_jenis_kendaraan=daftar_jenis_kendaraan)

@app.route('/simpan_master_item', methods=['POST'])
def simpan_master_item():
    if session.get('role') not in ['admin', 'budget']: return redirect('/')
    id_item = request.form.get('id_item')
    data = {"nama_jobs": request.form['nama_jobs'].strip().upper(), "kategori_item": request.form['kategori_item'], "kategori_part": request.form['kategori_part'], "interval_km": int(request.form['interval_km']) if request.form['interval_km'] else 10000, "kualitas_part": "GENUINE"}
    if id_item: supabase.table('master_item_pekerjaan').update(data).eq('id_item', id_item).execute(); flash("Master Part Berhasil Diperbarui!")
    else: supabase.table('master_item_pekerjaan').insert(data).execute(); flash("Master Part Baru Ditambahkan!")
    return redirect('/#tab-part')

@app.route('/hapus_master_item/<int:id_item>')
def hapus_master_item(id_item):
    if session.get('role') not in ['admin', 'budget']: return redirect('/')
    supabase.table('master_item_pekerjaan').delete().eq('id_item', id_item).execute(); return redirect('/#tab-part')

@app.route('/simpan_wilayah', methods=['POST'])
def simpan_wilayah():
    if session.get('role') not in ['admin', 'budget']: return redirect('/')
    id_w = request.form.get('id_wilayah')
    data = {"nama_wilayah": request.form.get('nama_wilayah').upper(), "margin_persen": int(request.form.get('margin_persen', 0))}
    if id_w: supabase.table('master_wilayah').update(data).eq('id_wilayah', id_w).execute()
    else: supabase.table('master_wilayah').insert(data).execute()
    return redirect('/#tab-legenda')

@app.route('/hapus_wilayah/<int:id_wilayah>')
def hapus_wilayah(id_wilayah):
    if session.get('role') not in ['admin', 'budget']: return redirect('/')
    supabase.table('master_wilayah').delete().eq('id_wilayah', id_wilayah).execute(); return redirect('/#tab-legenda')

@app.route('/simpan_customer', methods=['POST'])
def simpan_customer():
    if session.get('role') not in ['admin', 'budget']: return redirect('/')
    id_c = request.form.get('id_customer')
    data = {"jenis_usaha": request.form.get('jenis_usaha').upper(), "klasifikasi": request.form.get('klasifikasi').upper(), "margin_persen": int(request.form.get('margin_persen', 0))}
    if id_c: supabase.table('master_customer').update(data).eq('id_customer', id_c).execute()
    else: supabase.table('master_customer').insert(data).execute()
    return redirect('/#tab-legenda')

@app.route('/hapus_customer/<int:id_customer>')
def hapus_customer(id_customer):
    if session.get('role') not in ['admin', 'budget']: return redirect('/')
    supabase.table('master_customer').delete().eq('id_customer', id_customer).execute(); return redirect('/#tab-legenda')

@app.route('/simpan_jenis_kendaraan', methods=['POST'])
def simpan_jenis_kendaraan():
    if session.get('role') not in ['admin', 'budget']: return redirect('/')
    id_jk = request.form.get('id_jenis')
    data = {"jenis_kendaraan": request.form.get('jenis_kendaraan').upper(), "qty_ban_per_20k": int(request.form.get('qty_ban_per_20k', 0))}
    if id_jk: supabase.table('master_jenis_kendaraan').update(data).eq('id_jenis', id_jk).execute()
    else: supabase.table('master_jenis_kendaraan').insert(data).execute()
    return redirect('/#tab-legenda')

@app.route('/hapus_jenis_kendaraan/<int:id_jenis>')
def hapus_jenis_kendaraan(id_jenis):
    if session.get('role') not in ['admin', 'budget']: return redirect('/')
    supabase.table('master_jenis_kendaraan').delete().eq('id_jenis', id_jenis).execute(); return redirect('/#tab-legenda')

@app.route('/simpan_user', methods=['POST'])
def simpan_user():
    if session.get('role') != 'admin': return redirect('/')
    supabase.table('users_tunas').insert({"username": request.form.get('username'), "password": request.form.get('password'), "role": request.form.get('role')}).execute(); return redirect('/#tab-users')

@app.route('/hapus_user/<int:id_user>')
def hapus_user(id_user):
    if session.get('role') != 'admin': return redirect('/')
    supabase.table('users_tunas').delete().eq('id', id_user).execute(); return redirect('/#tab-users')

@app.route('/simpan_aturan_modal', methods=['POST'])
def simpan_aturan_modal():
    id_aturan = request.form.get('id_aturan')
    data_aturan = {"nama_aturan": request.form.get('nama_aturan'), "batas_km_jasa": int(request.form.get('batas_km_jasa', 0)), "batas_km_part": int(request.form.get('batas_km_part', 0)), "batas_bulan": int(request.form.get('batas_bulan', 0)), "ekstra_oli": request.form.get('ekstra_oli') == 'TRUE', "servis_awal_5rb": request.form.get('servis_awal_5rb') == 'TRUE'}
    if id_aturan: supabase.table('aturan_servis').update(data_aturan).eq('id_aturan', id_aturan).execute()
    else: supabase.table('aturan_servis').insert(data_aturan).execute()
    return redirect('/#tab-aturan')

@app.route('/hapus_aturan/<int:id_aturan>')
def hapus_aturan(id_aturan):
    supabase.table('aturan_servis').delete().eq('id_aturan', id_aturan).execute(); return redirect('/#tab-aturan')

@app.route('/simpan_harga_ban_modal', methods=['POST'])
def simpan_harga_ban_modal():
    id_ban = request.form.get('id_ban')
    data_ban = {"ukuran_ban": request.form.get('ukuran_ban'), "merk_ban": request.form.get('merk_ban').upper(), "status_merk": request.form.get('status_merk'), "jenis_ban": "H/T", "harga": int(request.form.get('harga', 0))}
    if id_ban: supabase.table('harga_ban').update({"harga": data_ban['harga']}).eq('id_ban', id_ban).execute()
    else: supabase.table('harga_ban').insert(data_ban).execute()
    return redirect('/#tab-ban')

@app.route('/kelola_part/<int:id_kendaraan>')
def kelola_part(id_kendaraan):
    if session.get('role') == 'marketing': return redirect('/')
    res_mobil = supabase.table('kendaraan').select('*').eq('id_kendaraan', id_kendaraan).execute()
    master_items = supabase.table('master_item_pekerjaan').select('*').order('nama_jobs', desc=False).execute().data
    res_saved = supabase.table('harga_dan_qty_item').select('*').eq('id_kendaraan', id_kendaraan).execute()
    saved_items = {x['id_item']: x for x in res_saved.data}
    for item in master_items:
        saved = saved_items.get(item['id_item'])
        if saved: item['qty'], item['harga_satuan'], item['interval_km'], item['kategori_part'] = saved['jumlah_qty'], saved['harga_satuan'], saved.get('interval_custom') or item['interval_km'], saved.get('kategori_part_custom') or item['kategori_part']
        else: item['qty'], item['harga_satuan'] = 0, 0
    return render_template('kelola_part.html', mobil=res_mobil.data[0], daftar_item=master_items)

@app.route('/simpan_part_mobil/<int:id_kendaraan>', methods=['POST'])
def simpan_part_mobil(id_kendaraan):
    id_items = request.form.getlist('id_item[]')
    intervals, qtys, hargas, kategori_parts = request.form.getlist('interval_km[]'), request.form.getlist('qty[]'), request.form.getlist('harga_satuan[]'), request.form.getlist('kategori_part[]')
    data_insert = [{"id_kendaraan": id_kendaraan, "id_item": int(id_items[i]), "jumlah_qty": int(qtys[i]) if qtys[i] else 0, "harga_satuan": int(hargas[i]) if hargas[i] else 0, "interval_custom": int(intervals[i]) if intervals[i] else 0, "kategori_part_custom": kategori_parts[i], "tahun_berlaku": 2026} for i in range(len(id_items))]
    supabase.table('harga_dan_qty_item').delete().eq('id_kendaraan', id_kendaraan).execute()
    if data_insert: supabase.table('harga_dan_qty_item').insert(data_insert).execute()
    return redirect(f'/?id_kalkulator={id_kendaraan}#tab-kalkulator')

@app.route('/form_kendaraan')
def form_kendaraan(): 
    if session.get('role') == 'marketing': return redirect('/')
    return render_template('tambah_kendaraan.html', daftar_aturan=supabase.table('aturan_servis').select('*').execute().data)

@app.route('/simpan_kendaraan', methods=['POST'])
def simpan_kendaraan():
    brand, model, tahun, jenis = request.form['brand'].upper(), request.form['model'].upper(), int(request.form['tahun']), request.form['jenis_kendaraan']
    descs, tipes, matics, manuals, ccs, mesins, bakars, bans, oems, aturans = request.form.getlist('description[]'), request.form.getlist('tipe[]'), request.form.getlist('matic[]'), request.form.getlist('manual[]'), request.form.getlist('cc[]'), request.form.getlist('tipe_mesin[]'), request.form.getlist('bahan_bakar[]'), request.form.getlist('kode_ban[]'), request.form.getlist('merk_oem[]'), request.form.getlist('id_aturan_servis[]')
    data_insert = []
    for i in range(len(descs)):
        kb, mo = bans[i].strip(), oems[i].strip().upper()
        if not supabase.table('harga_ban').select('*').eq('ukuran_ban', kb).eq('merk_ban', mo).execute().data: supabase.table('harga_ban').insert({"ukuran_ban": kb, "merk_ban": mo, "status_merk": "OEM", "harga": 0, "jenis_ban": "H/T"}).execute()
        data_insert.append({"brand": brand, "model": model, "tahun_kendaraan": tahun, "jenis_kendaraan": jenis, "description": descs[i].upper(), "tipe": tipes[i].upper(), "matic": matics[i], "manual": manuals[i], "cc": int(ccs[i]) if ccs[i] else None, "tipe_mesin": mesins[i].upper() if mesins[i] else None, "bahan_bakar": bakars[i], "kode_ban": kb, "merk_oem": mo, "id_aturan_servis": int(aturans[i]) if aturans[i] else None})
    supabase.table('kendaraan').insert(data_insert).execute()
    return redirect('/#tab-kendaraan')

def open_browser(): webbrowser.open_new('http://127.0.0.1:5000/')
if __name__ == '__main__':
    Timer(1, open_browser).start()
    app.run(debug=True)