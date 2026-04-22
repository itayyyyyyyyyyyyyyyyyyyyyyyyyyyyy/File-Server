from flask import Flask, request, send_file, jsonify, render_template
from werkzeug.utils import secure_filename
import os
import threading
import time
from datetime import datetime

app = Flask(__name__)

UPLOAD_FOLDER = 'uploads'
AUTO_DELETE_SECONDS = 15 * 60

app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

CONVERT_MAP = {
    'png':  {'type': 'image',    'targets': ['jpg', 'jpeg', 'webp', 'gif', 'bmp', 'ico']},
    'jpg':  {'type': 'image',    'targets': ['png', 'webp', 'gif', 'bmp', 'ico']},
    'jpeg': {'type': 'image',    'targets': ['png', 'webp', 'gif', 'bmp', 'ico']},
    'webp': {'type': 'image',    'targets': ['png', 'jpg', 'gif', 'bmp']},
    'gif':  {'type': 'image',    'targets': ['png', 'jpg', 'webp', 'bmp']},
    'bmp':  {'type': 'image',    'targets': ['png', 'jpg', 'webp', 'gif']},
    'ico':  {'type': 'image',    'targets': ['png', 'jpg']},
    'pdf':  {'type': 'document', 'targets': ['txt']},
    'docx': {'type': 'document', 'targets': ['txt', 'pdf']},
    'txt':  {'type': 'document', 'targets': ['pdf']},
    'md':   {'type': 'document', 'targets': ['txt', 'pdf']},
    'mp3':  {'type': 'audio',    'targets': ['wav', 'ogg', 'flac', 'aac']},
    'wav':  {'type': 'audio',    'targets': ['mp3', 'ogg', 'flac', 'aac']},
    'ogg':  {'type': 'audio',    'targets': ['mp3', 'wav', 'flac']},
    'flac': {'type': 'audio',    'targets': ['mp3', 'wav', 'ogg']},
    'aac':  {'type': 'audio',    'targets': ['mp3', 'wav', 'ogg']},
    'm4a':  {'type': 'audio',    'targets': ['mp3', 'wav', 'ogg', 'flac']},
    'mp4':  {'type': 'audio',    'targets': ['mp3', 'wav', 'ogg', 'flac', 'aac']},
    'mkv':  {'type': 'audio',    'targets': ['mp3', 'wav', 'ogg', 'flac']},
    'avi':  {'type': 'audio',    'targets': ['mp3', 'wav', 'ogg']},
    'mov':  {'type': 'audio',    'targets': ['mp3', 'wav', 'ogg', 'aac']},
    'webm': {'type': 'audio',    'targets': ['mp3', 'wav', 'ogg']},
}

def auto_delete_worker():
    while True:
        try:
            now = time.time()
            for filename in os.listdir(UPLOAD_FOLDER):
                filepath = os.path.join(UPLOAD_FOLDER, filename)
                if os.path.isfile(filepath):
                    age = now - os.path.getmtime(filepath)
                    if age > AUTO_DELETE_SECONDS:
                        os.remove(filepath)
                        print(f"Auto-gelöscht: {filename}")
        except Exception as e:
            print(f"Auto-Delete Fehler: {e}")
        time.sleep(30)

delete_thread = threading.Thread(target=auto_delete_worker, daemon=True)
delete_thread.start()

def format_expires(seconds_left):
    if seconds_left <= 0:
        return "gleich"
    minutes = int(seconds_left // 60)
    secs = int(seconds_left % 60)
    if minutes > 0:
        return f"{minutes}m {secs}s"
    return f"{secs}s"

def format_size(bytes):
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes < 1024:
            return f"{bytes:.1f} {unit}"
        bytes /= 1024
    return f"{bytes:.1f} TB"

def get_folder_size(folder_path):
    total = 0
    for dirpath, _, filenames in os.walk(folder_path):
        for f in filenames:
            fp = os.path.join(dirpath, f)
            try:
                total += os.path.getsize(fp)
            except Exception:
                pass
    return total

def get_folder_mtime(folder_path):
    latest = 0
    for dirpath, _, filenames in os.walk(folder_path):
        for f in filenames:
            fp = os.path.join(dirpath, f)
            try:
                mt = os.path.getmtime(fp)
                if mt > latest:
                    latest = mt
            except Exception:
                pass
    return latest if latest else os.path.getmtime(folder_path)

def get_file_info():
    files = []
    folders = []
    now = time.time()
    try:
        for entry_name in os.listdir(UPLOAD_FOLDER):
            entry_path = os.path.join(UPLOAD_FOLDER, entry_name)
            if os.path.isdir(entry_path):
                size = get_folder_size(entry_path)
                mtime = get_folder_mtime(entry_path)
                age = now - mtime
                seconds_left = AUTO_DELETE_SECONDS - age
                expires_pct = max(0, (seconds_left / AUTO_DELETE_SECONDS) * 100)
                file_count = sum(len(fs) for _, _, fs in os.walk(entry_path))
                folders.append({
                    'name': entry_name,
                    'is_folder': True,
                    'size': size,
                    'size_readable': format_size(size),
                    'time': datetime.fromtimestamp(mtime).strftime('%d.%m.%Y %H:%M'),
                    'expires_in': format_expires(seconds_left),
                    'expires_pct': round(expires_pct, 1),
                    'file_count': file_count,
                })
            elif os.path.isfile(entry_path):
                size = os.path.getsize(entry_path)
                mtime = os.path.getmtime(entry_path)
                age = now - mtime
                seconds_left = AUTO_DELETE_SECONDS - age
                expires_pct = max(0, (seconds_left / AUTO_DELETE_SECONDS) * 100)
                ext = entry_name.rsplit('.', 1)[-1].lower() if '.' in entry_name else ''
                conv_info = CONVERT_MAP.get(ext, {})
                files.append({
                    'name': entry_name,
                    'is_folder': False,
                    'size': size,
                    'size_readable': format_size(size),
                    'time': datetime.fromtimestamp(mtime).strftime('%d.%m.%Y %H:%M'),
                    'expires_in': format_expires(seconds_left),
                    'expires_pct': round(expires_pct, 1),
                    'file_type': conv_info.get('type', 'other'),
                    'convertible': bool(conv_info),
                    'convert_targets': conv_info.get('targets', []),
                })
        folders.sort(key=lambda x: x['time'], reverse=True)
        files.sort(key=lambda x: x['time'], reverse=True)
    except Exception as e:
        print(f"Fehler: {e}")
    return folders + files

def convert_image(src_path, dst_path, target_ext):
    from PIL import Image
    img = Image.open(src_path)
    fmt = target_ext.upper()
    if fmt == 'JPG':
        fmt = 'JPEG'
    if fmt == 'ICO':
        img = img.resize((256, 256))
    if fmt == 'JPEG' and img.mode in ('RGBA', 'P'):
        img = img.convert('RGB')
    img.save(dst_path, format=fmt)

def convert_document(src_path, dst_path, src_ext, target_ext):
    if src_ext == 'pdf' and target_ext == 'txt':
        import fitz
        doc = fitz.open(src_path)
        text = "\n\n".join(page.get_text() for page in doc)
        with open(dst_path, 'w', encoding='utf-8') as f:
            f.write(text)
    elif src_ext == 'docx' and target_ext == 'txt':
        from docx import Document
        doc = Document(src_path)
        text = "\n".join(p.text for p in doc.paragraphs)
        with open(dst_path, 'w', encoding='utf-8') as f:
            f.write(text)
    elif src_ext == 'docx' and target_ext == 'pdf':
        from docx import Document
        from fpdf import FPDF
        doc = Document(src_path)
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font('Helvetica', size=11)
        for para in doc.paragraphs:
            line = para.text.encode('latin-1', errors='replace').decode('latin-1')
            pdf.multi_cell(0, 8, line)
        pdf.output(dst_path)
    elif src_ext in ('txt', 'md') and target_ext == 'pdf':
        from fpdf import FPDF
        with open(src_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font('Helvetica', size=11)
        for line in content.splitlines():
            safe = line.encode('latin-1', errors='replace').decode('latin-1')
            pdf.multi_cell(0, 8, safe)
        pdf.output(dst_path)
    else:
        raise ValueError(f"Konvertierung {src_ext} → {target_ext} nicht unterstützt")

def convert_audio(src_path, dst_path, target_ext):
    from pydub import AudioSegment
    audio = AudioSegment.from_file(src_path)
    fmt = target_ext
    if fmt == 'aac':
        fmt = 'adts'
    audio.export(dst_path, format=fmt)

def safe_relative_path(rel_path):
    parts = []
    for part in rel_path.replace('\\', '/').split('/'):
        clean = secure_filename(part)
        if clean and clean != '.':
            parts.append(clean)
    if not parts:
        return None
    result = os.path.join(*parts)
    full = os.path.abspath(os.path.join(UPLOAD_FOLDER, result))
    if not full.startswith(os.path.abspath(UPLOAD_FOLDER)):
        return None
    return result

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/files', methods=['GET'])
def list_files():
    return jsonify(get_file_info())

@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'Keine Datei vorhanden'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Keine Datei ausgewählt'}), 400
    relative_path = request.form.get('relativePath', '').strip()
    if relative_path and '/' in relative_path:
        safe_rel = safe_relative_path(relative_path)
        if not safe_rel:
            return jsonify({'error': 'Ungültiger Dateipfad'}), 400
        filepath = os.path.join(UPLOAD_FOLDER, safe_rel)
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        display_name = safe_rel
    else:
        filename = secure_filename(file.filename)
        if not filename:
            filename = "upload_" + datetime.now().strftime('%Y%m%d_%H%M%S')
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        display_name = filename
    try:
        file.save(filepath)
        return jsonify({'success': True, 'message': f'"{display_name}" hochgeladen', 'filename': display_name}), 201
    except Exception as e:
        return jsonify({'error': f'Fehler beim Hochladen: {str(e)}'}), 500

@app.route('/api/convert/<filename>', methods=['POST'])
def convert_file(filename):
    data = request.get_json()
    if not data or 'target' not in data:
        return jsonify({'error': 'Zielformat fehlt'}), 400
    target_ext = data['target'].lower().lstrip('.')
    safe_name = secure_filename(filename)
    src_path = os.path.join(UPLOAD_FOLDER, safe_name)
    if not os.path.abspath(src_path).startswith(os.path.abspath(UPLOAD_FOLDER)):
        return jsonify({'error': 'Ungültiger Dateipfad'}), 400
    if not os.path.exists(src_path):
        return jsonify({'error': 'Datei nicht gefunden'}), 404
    src_ext = safe_name.rsplit('.', 1)[-1].lower() if '.' in safe_name else ''
    conv_info = CONVERT_MAP.get(src_ext, {})
    if not conv_info:
        return jsonify({'error': f'Dateityp ".{src_ext}" wird nicht unterstützt'}), 400
    if target_ext not in conv_info.get('targets', []):
        return jsonify({'error': f'Konvertierung zu ".{target_ext}" nicht möglich'}), 400
    base_name = safe_name.rsplit('.', 1)[0] if '.' in safe_name else safe_name
    out_name = f"{base_name}_konvertiert.{target_ext}"
    dst_path = os.path.join(UPLOAD_FOLDER, out_name)
    try:
        file_type = conv_info['type']
        if file_type == 'image':
            convert_image(src_path, dst_path, target_ext)
        elif file_type == 'document':
            convert_document(src_path, dst_path, src_ext, target_ext)
        elif file_type == 'audio':
            convert_audio(src_path, dst_path, target_ext)
        else:
            return jsonify({'error': 'Unbekannter Dateityp'}), 400
        return jsonify({'success': True, 'message': f'"{safe_name}" erfolgreich zu .{target_ext} konvertiert', 'output_filename': out_name}), 200
    except ImportError as e:
        missing = str(e).split("'")[1] if "'" in str(e) else str(e)
        return jsonify({'error': f'Fehlende Bibliothek: pip install {missing}'}), 500
    except Exception as e:
        return jsonify({'error': f'Konvertierung fehlgeschlagen: {str(e)}'}), 500

@app.route('/api/folder/<foldername>', methods=['GET'])
def list_folder(foldername):
    safe_name = secure_filename(foldername)
    folder_path = os.path.join(UPLOAD_FOLDER, safe_name)
    if not os.path.abspath(folder_path).startswith(os.path.abspath(UPLOAD_FOLDER)):
        return jsonify({'error': 'Ungültiger Pfad'}), 400
    if not os.path.isdir(folder_path):
        return jsonify({'error': 'Ordner nicht gefunden'}), 404
    files = []
    for dirpath, dirnames, filenames in os.walk(folder_path):
        dirnames.sort()
        for fname in sorted(filenames):
            fpath = os.path.join(dirpath, fname)
            rel = os.path.relpath(fpath, folder_path)
            size = os.path.getsize(fpath)
            mtime = os.path.getmtime(fpath)
            ext = fname.rsplit('.', 1)[-1].lower() if '.' in fname else ''
            conv_info = CONVERT_MAP.get(ext, {})
            files.append({
                'name': fname,
                'relative_path': rel.replace('\\', '/'),
                'full_path': os.path.join(safe_name, rel).replace('\\', '/'),
                'size_readable': format_size(size),
                'time': datetime.fromtimestamp(mtime).strftime('%d.%m.%Y %H:%M'),
                'file_type': conv_info.get('type', 'other'),
            })
    return jsonify({'folder': safe_name, 'files': files})

@app.route('/api/download-folder/<foldername>', methods=['GET'])
def download_folder(foldername):
    import zipfile, io
    safe_name = secure_filename(foldername)
    folder_path = os.path.join(UPLOAD_FOLDER, safe_name)
    if not os.path.abspath(folder_path).startswith(os.path.abspath(UPLOAD_FOLDER)):
        return jsonify({'error': 'Ungültiger Pfad'}), 400
    if not os.path.isdir(folder_path):
        return jsonify({'error': 'Ordner nicht gefunden'}), 404
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for dirpath, _, filenames in os.walk(folder_path):
            for fname in filenames:
                fpath = os.path.join(dirpath, fname)
                arcname = os.path.join(safe_name, os.path.relpath(fpath, folder_path))
                zf.write(fpath, arcname)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=f"{safe_name}.zip", mimetype='application/zip')

@app.route('/api/delete-folder/<foldername>', methods=['DELETE'])
def delete_folder(foldername):
    import shutil
    safe_name = secure_filename(foldername)
    folder_path = os.path.join(UPLOAD_FOLDER, safe_name)
    if not os.path.abspath(folder_path).startswith(os.path.abspath(UPLOAD_FOLDER)):
        return jsonify({'error': 'Ungültiger Pfad'}), 400
    if not os.path.isdir(folder_path):
        return jsonify({'error': 'Ordner nicht gefunden'}), 404
    try:
        shutil.rmtree(folder_path)
        return jsonify({'success': True, 'message': f'Ordner "{foldername}" gelöscht'}), 200
    except Exception as e:
        return jsonify({'error': f'Fehler beim Löschen: {str(e)}'}), 500

@app.route('/api/download/<filename>', methods=['GET'])
def download_file(filename):
    try:
        filepath = os.path.join(UPLOAD_FOLDER, secure_filename(filename))
        if not os.path.abspath(filepath).startswith(os.path.abspath(UPLOAD_FOLDER)):
            return jsonify({'error': 'Ungültiger Dateipfad'}), 400
        if not os.path.exists(filepath):
            return jsonify({'error': 'Datei nicht gefunden'}), 404
        return send_file(filepath, as_attachment=True)
    except Exception as e:
        return jsonify({'error': f'Fehler beim Download: {str(e)}'}), 500

@app.route('/api/delete/<filename>', methods=['DELETE'])
def delete_file(filename):
    try:
        filepath = os.path.join(UPLOAD_FOLDER, secure_filename(filename))
        if not os.path.abspath(filepath).startswith(os.path.abspath(UPLOAD_FOLDER)):
            return jsonify({'error': 'Ungültiger Dateipfad'}), 400
        if not os.path.exists(filepath):
            return jsonify({'error': 'Datei nicht gefunden'}), 404
        os.remove(filepath)
        return jsonify({'success': True, 'message': f'Datei "{filename}" gelöscht'}), 200
    except Exception as e:
        return jsonify({'error': f'Fehler beim Löschen: {str(e)}'}), 500

@app.route('/api/stats', methods=['GET'])
def get_stats():
    files = get_file_info()
    total_size = sum(f['size'] for f in files)
    return jsonify({
        'total_files': len(files),
        'total_size': format_size(total_size),
        'total_size_bytes': total_size
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
