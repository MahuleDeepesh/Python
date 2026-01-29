from flask import Flask, render_template, jsonify, request
import os
import xml.etree.ElementTree as ET
import json
from datetime import datetime
from werkzeug.utils import secure_filename
import shutil

app = Flask(__name__, static_folder='static', template_folder='templates')


def load_questions(tech):
    path = os.path.join('data', f'{tech.lower()}.xml')
    if not os.path.exists(path):
        return []
    tree = ET.parse(path)
    root = tree.getroot()
    questions = []
    for q in root.findall('question'):
        qid = q.get('id')
        text = q.findtext('text')
        options = [opt.text for opt in q.findall('option')]
        answer = q.findtext('answer')
        questions.append({
            'id': qid,
            'text': text,
            'options': options,
            'answer': answer
        })
    return questions


@app.route('/')
def index():
    techs = [fname[:-4] for fname in os.listdir('data') if fname.endswith('.xml')]
    return render_template('index.html', techs=techs)


@app.route('/questions')
def questions():
    tech = request.args.get('tech', 'python')
    qs = load_questions(tech)
    return jsonify({'tech': tech, 'questions': qs})


def save_conversation_entry(tech, qid, system_msg, candidate_ans, feedback, session=None):
    ts = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
    base = os.path.join('results', session) if session else os.path.join('results')
    os.makedirs(base, exist_ok=True)
    fname = f'{tech}_{ts}.json'
    path = os.path.join(base, fname)
    entry = {
        'timestamp': ts,
        'tech': tech,
        'question_id': qid,
        'system': system_msg,
        'candidate': candidate_ans,
        'feedback': feedback,
        'session': session
    }
    # append to file (create if doesn't exist)
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            data = []
    else:
        data = []
    data.append(entry)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    return path


@app.route('/upload_media', methods=['POST'])
def upload_media():
    # Accepts multipart/form-data with fields: tech, qid, file, session
    tech = request.form.get('tech', 'unknown')
    qid = request.form.get('qid', None)
    session = request.form.get('session')
    f = request.files.get('file')
    if f is None:
        return jsonify({'error': 'no file provided'}), 400

    filename = secure_filename(f.filename)
    ts = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
    outdir = os.path.join('results', session) if session else os.path.join('results')
    os.makedirs(outdir, exist_ok=True)
    # prefix file with tech and timestamp
    save_name = f"{tech}_{qid or 'q'}_{ts}_{filename}"
    path = os.path.join(outdir, save_name)
    f.save(path)

    # record an entry for this media capture
    try:
        save_conversation_entry(tech, qid, f"media:{save_name}", '', f"media saved: {save_name}", session=session)
    except Exception:
        pass

    return jsonify({'saved': path})


@app.route('/answer', methods=['POST'])
def answer():
    payload = request.get_json() or {}
    tech = payload.get('tech', 'python')
    session = payload.get('session')
    qid = payload.get('qid')
    candidate = payload.get('answer', '')

    qs = load_questions(tech)
    q = None
    for item in qs:
        if item.get('id') == str(qid) or item.get('id') == qid:
            q = item
            break

    system_msg = ''
    feedback = ''
    follow_up = ''

    if q is None:
        system_msg = 'Question not found.'
        feedback = 'Unable to evaluate — question not found.'
        follow_up = 'Please select another question.'
    else:
        system_msg = q.get('text')
        expected = (q.get('answer') or '').strip().lower()
        cand = (candidate or '').strip().lower()
        # Simple evaluation / follow-up heuristics
        if len(cand) < 10:
            feedback = 'Answer seems short; please elaborate.'
            follow_up = 'Can you expand on that answer with an example or more detail?'
        elif expected and expected in cand:
            feedback = 'Good — you mentioned key points.'
            follow_up = 'Can you provide a short code example or practical use-case?'
        else:
            feedback = 'Partially correct or missing key terms.'
            follow_up = f'Consider covering: "{expected}". Would you like a hint?'

    saved_path = save_conversation_entry(tech, qid, system_msg, candidate, feedback, session=session)

    return jsonify({
        'feedback': feedback,
        'follow_up': follow_up,
        'saved': saved_path
    })


@app.route('/delete_session', methods=['POST'])
def delete_session():
    payload = request.get_json() or {}
    session = payload.get('session')
    if not session:
        return jsonify({'error': 'no session provided'}), 400
    path = os.path.join('results', session)
    if os.path.exists(path) and os.path.isdir(path):
        try:
            shutil.rmtree(path)
            return jsonify({'deleted': True})
        except Exception as e:
            return jsonify({'deleted': False, 'error': str(e)}), 500
    return jsonify({'deleted': False, 'reason': 'not found'})


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)
