from flask import Flask, request, jsonify
from flask_cors import CORS
import re
from collections import defaultdict

app = Flask(__name__)
CORS(app)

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

skip_re = re.compile(
    r'MERLO MAYORISTA|PRECIOS CON IVA|IMAGENES SON|CATALOGO|CARLOS GARDEL|'
    r'HORARIOS|CERRADO|TRABAJAMOS|DISTRIBUYENDO|WEBSITE|WWW\.|SIN CARGO|'
    r'EDICION|NUEVO TAMAÑO|Llevando|PROMOS\b|Seguimos|COMBO|ComboFavinco|'
    r'^\d{5,}$|^[A-Z]{1,2}\d{4}$',
    re.IGNORECASE
)
price_re = re.compile(r'\$\s*([\d\.]+,\d{2})')
cod_re = re.compile(r'^Cod[:\s]*$', re.IGNORECASE)
num_re = re.compile(r'^\d{2,6}$')

def parsear_pagedata(page_data):
    products = []
    seen = set()

    for page_items in page_data:
        # Group items by ex (element x0 = same LTTextBox in pdfminer)
        groups = defaultdict(list)
        for it in page_items:
            groups[it['ex']].append(it)

        # Build elements: each group → one element with combined text
        elements = []
        for ex, items in groups.items():
            items_sorted = sorted(items, key=lambda i: i['y'])
            text = ' '.join(i['s'] for i in items_sorted).strip()
            if not text:
                continue
            xs = [i['x'] for i in items_sorted]
            ys = [i['y'] for i in items_sorted]
            x0 = min(xs)
            y0 = min(ys)
            x1 = max(i['x'] + i.get('w', 10) for i in items_sorted)
            y1 = max(ys)
            cx = (x0 + x1) / 2
            elements.append({
                'text': text,
                'x': x0, 'y': y0,
                'x1': x1, 'y1': y1,
                'cx': cx, 'ex': ex
            })

        # Find Cod: labels
        for cod_label in [e for e in elements if cod_re.match(e['text'])]:
            # Find code number to the right at same y
            cod_num_el = None
            for el in elements:
                if not num_re.match(el['text'].strip()):
                    continue
                if abs(el['y'] - cod_label['y']) > 10:
                    continue
                if el['x'] <= cod_label['x']:
                    continue
                if not cod_num_el or el['x'] < cod_num_el['x']:
                    cod_num_el = el
            if not cod_num_el:
                continue
            cod = cod_num_el['text'].strip()
            if cod in seen:
                continue
            cod_cx = cod_num_el['cx']

            # Find price above Cod: at same cx ±80
            price_el = None
            for el in elements:
                if not price_re.search(el['text']):
                    continue
                if el['y'] > cod_label['y'] - 3:
                    continue
                if el['y'] < cod_label['y'] - 200:
                    continue
                if abs(el['cx'] - cod_cx) > 80:
                    continue
                if not price_el or el['y'] > price_el['y']:
                    price_el = el
            if not price_el:
                continue

            pm = price_re.search(price_el['text'])
            if not pm:
                continue
            price = int(float(pm.group(1).replace('.', '').replace(',', '.')))
            if price < 50 or price > 50000000:
                continue

            # Find name: above price, same cx ±80
            name_el = None
            for el in elements:
                if el == price_el:
                    continue
                if price_re.search(el['text']):
                    continue
                if cod_re.match(el['text']):
                    continue
                if num_re.match(el['text'].strip()):
                    continue
                if el['y'] >= price_el['y'] - 3:
                    continue
                if el['y'] < cod_label['y'] - 250:
                    continue
                if abs(el['cx'] - price_el['cx']) > 80:
                    continue
                if skip_re.search(el['text']):
                    continue
                if len(el['text'].strip()) < 3:
                    continue
                if not name_el or el['y'] > name_el['y']:
                    name_el = el
            if not name_el:
                continue

            nombre = name_el['text'].replace('\n', ' ')
            nombre = re.sub(r'\s*\(\d+X[BU]\)\s*', ' ', nombre, flags=re.IGNORECASE).strip()
            nombre = re.sub(r'\s+', ' ', nombre).strip()
            if len(nombre) < 3 or skip_re.search(nombre):
                continue

            seen.add(cod)
            products.append({
                'nombre': nombre,
                'precio': price,
                'codigo': cod,
                'emoji': get_emoji(nombre)
            })

    return products


@app.route('/parsepdf', methods=['POST', 'OPTIONS'])
def parsepdf():
    if request.method == 'OPTIONS':
        return '', 200
    try:
        data = request.get_json(force=True)
        if not data or 'pageData' not in data:
            return jsonify({'error': 'No pageData received'}), 400
        products = parsear_pagedata(data['pageData'])
        return jsonify({'productos': products})
    except Exception as e:
        import traceback
        return jsonify({'error': str(e), 'trace': traceback.format_exc()}), 500


@app.route('/health')
def health():
    return jsonify({'ok': True})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)
