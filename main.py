from flask import Flask, request, jsonify
from flask_cors import CORS
import re, io
from collections import defaultdict
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextBox, LTTextLine

app = Flask(__name__)
CORS(app)

def parsear_pdf(pdf_bytes):
    products = []
    seen = set()
    price_re = re.compile(r'\$\s*([\d\.]+,\d{2})')
    cod_re = re.compile(r'^Cod[:\s]*$', re.IGNORECASE)
    num_re = re.compile(r'^\d+$')
    skip_re = re.compile(r'MERLO MAYORISTA|PRECIOS CON IVA|IMAGENES SON|CATALOGO|CARLOS GARDEL|HORARIOS|CERRADO|TRABAJAMOS|DISTRIBUYENDO|WEBSITE|WWW\.|SIN CARGO|EDICION|NUEVO TAMAÑO|Llevando|PROMOS\b', re.IGNORECASE)

    def get_emoji(n):
        n = n.lower()
        if re.search(r'leche|yogur|crema|queso|manteca|mozzarella|cheddar|gouda|brie|provoleta', n): return '🥛'
        if re.search(r'aceite', n): return '🫙'
        if re.search(r'harina|arroz|fideo|azucar|pasta|spaghetti', n): return '🌾'
        if re.search(r'yerba', n): return '🧉'
        if re.search(r'lavandina|jabon|detergente|limpia|suaviz', n): return '🧴'
        if re.match(r'^agua', n): return '💧'
        if re.search(r'vino|cerveza|gaseosa|jugo|cunnington|soda|fernet|espumante|vermut|vodka|gin', n): return '🥤'
        if re.search(r'chocolat|cacao', n): return '🍫'
        return '📦'

    pdf_file = io.BytesIO(pdf_bytes)

    for page_num, page_layout in enumerate(extract_pages(pdf_file)):
        if page_num < 3:
            continue

        elements = []
        for element in page_layout:
            if isinstance(element, LTTextBox):
                text = element.get_text().strip()
                if text:
                    elements.append({
                        'text': text,
                        'x': element.x0,
                        'y': element.y0,
                        'x1': element.x1,
                        'y1': element.y1,
                        'cx': (element.x0 + element.x1) / 2
                    })

        for cod_label in [e for e in elements if cod_re.match(e['text'])]:
            cod_num_el = None
            for el in elements:
                if not num_re.match(el['text'].strip()): continue
                if abs(el['y'] - cod_label['y']) > 8: continue
                if el['x'] <= cod_label['x']: continue
                if not cod_num_el or el['x'] < cod_num_el['x']: cod_num_el = el
            if not cod_num_el: continue
            cod = cod_num_el['text'].strip()
            if cod in seen: continue
            cod_cx = cod_num_el['cx']

            price_el = None
            for el in elements:
                if not price_re.search(el['text']): continue
                if el['y'] <= cod_label['y'] - 3: continue
                if el['y'] < cod_label['y'] - 200: continue
                if abs(el['cx'] - cod_cx) > 80: continue
                if not price_el or el['y'] < price_el['y']: price_el = el
            if not price_el: continue

            pm = price_re.search(price_el['text'])
            if not pm: continue
            price = int(float(pm.group(1).replace('.', '').replace(',', '.')))
            if price < 50 or price > 500000000: continue

            name_el = None
            for el in elements:
                if el == price_el: continue
                if price_re.search(el['text']): continue
                if cod_re.match(el['text']): continue
                if num_re.match(el['text'].strip()): continue
                if el['y'] >= price_el['y'] - 3: continue
                if el['y'] < cod_label['y'] - 200: continue
                if abs(el['cx'] - price_el['cx']) > 80: continue
                if skip_re.search(el['text']): continue
                if not name_el or el['y'] > name_el['y']: name_el = el
            if not name_el: continue

            nombre = name_el['text'].replace('\n', ' ')
            nombre = re.sub(r'\s*\(\d+X[BU]\)\s*', ' ', nombre, flags=re.IGNORECASE).strip()
            nombre = re.sub(r'\s+', ' ', nombre).strip()
            if len(nombre) < 3 or skip_re.search(nombre): continue

            seen.add(cod)
            products.append({'nombre': nombre, 'precio': price, 'codigo': cod, 'emoji': get_emoji(nombre)})

    return products


@app.route('/parsepdf', methods=['POST', 'OPTIONS'])
def parsepdf():
    if request.method == 'OPTIONS':
        return '', 200
    try:
        pdf_bytes = request.data
        if not pdf_bytes:
            return jsonify({'error': 'No PDF received'}), 400
        products = parsear_pdf(pdf_bytes)
        return jsonify({'productos': products})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/health')
def health():
    return jsonify({'ok': True})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)
