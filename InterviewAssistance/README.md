Interview Assistant

Quick start

1. Create a virtual environment and activate it.

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

2. Open http://127.0.0.1:5000 in Chrome or Edge (desktop) for speech recognition support.

Notes
- The app reads question XML files from the `data` folder (e.g., `data/python.xml`).
- Voice features use the browser Web Speech API — ensure you're on localhost (or served via HTTPS) and using a supported browser.
- To add technologies, add more XML files to `data/` following the same format.
