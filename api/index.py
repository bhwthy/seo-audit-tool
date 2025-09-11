import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, render_template, request, jsonify, send_file
import json
from datetime import datetime
from seo_audit import SEOAuditor
from batch_seo_audit import BatchSEOAuditor
import threading
import uuid

app = Flask(__name__)
app.secret_key = 'seo-audit-dashboard-secret-key'

audit_results = {}
batch_results = {}

@app.route('/')
def index():
    return 'SEO Audit Tool is running on Vercel!'

@app.route('/api/audit', methods=['POST'])
def run_audit():
    data = request.get_json()
    url = data.get('url', '').strip()
    if not url:
        return jsonify({'error': 'URL is required'}), 400
    audit_id = str(uuid.uuid4())
    try:
        def audit_thread():
            auditor = SEOAuditor(url)
            results = auditor.run_full_audit()
            audit_results[audit_id] = results
        thread = threading.Thread(target=audit_thread)
        thread.start()
        return jsonify({'audit_id': audit_id, 'status': 'started', 'message': 'Audit started successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/audit/<audit_id>')
def get_audit_result(audit_id):
    if audit_id not in audit_results:
        return jsonify({'status': 'running'}), 202
    results = audit_results[audit_id]
    if 'error' in results:
        return jsonify({'error': results['error']}), 400
    return jsonify({'status': 'completed', 'results': results})

@app.route('/api/batch-audit', methods=['POST'])
def run_batch_audit():
    data = request.get_json()
    urls = data.get('urls', [])
    max_workers = data.get('max_workers', 3)
    if not urls:
        return jsonify({'error': 'URLs are required'}), 400
    batch_id = str(uuid.uuid4())
    try:
        def batch_audit_thread():
            batch_auditor = BatchSEOAuditor()
            batch_auditor.audit_websites(urls, max_workers=max_workers)
            batch_results[batch_id] = {
                'results': batch_auditor.results,
                'failed_audits': batch_auditor.failed_audits,
                'comparison': batch_auditor.generate_comparison_report()
            }
        thread = threading.Thread(target=batch_audit_thread)
        thread.start()
        return jsonify({'batch_id': batch_id, 'status': 'started', 'message': 'Batch audit started successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/batch-audit/<batch_id>')
def get_batch_audit_result(batch_id):
    if batch_id not in batch_results:
        return jsonify({'status': 'running'}), 202
    return jsonify({'status': 'completed', 'results': batch_results[batch_id]})

@app.route('/api/download/<audit_id>')
def download_report(audit_id):
    if audit_id not in audit_results:
        return jsonify({'error': 'Audit not found'}), 404
    results = audit_results[audit_id]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"seo_audit_{timestamp}.json"
    filepath = os.path.join('/tmp', filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    return send_file(filepath, as_attachment=True, download_name=filename)

def handler(event, context):
    from vercel_wsgi import handle_request
    return handle_request(app, event, context)

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
