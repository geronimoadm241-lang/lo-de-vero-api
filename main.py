from flask import Flask, request, jsonify
from flask_cors import CORS
import re
from collections import defaultdict

app = Flask(__name__)
CORS(app)

@app.route('/parsepdf', methods=['POST', 'OPTIONS'])
def parsepdf():
    if request.method == 'OPTIONS':
        return '', 200
    data = request.get_json(force=True)
    page_data = data.get('pageData', [])
    # Return raw sample for debugging
    sample = page_data[0][:15] if page_data and page_data[0] else []
    return jsonify({'productos': [], 'debug': {'pages': len(page_data), 'sample': sample}})

@app.route('/health')
def health():
    return jsonify({'ok': True, 'v': 2})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)
