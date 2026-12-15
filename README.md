# Smart Electric Bill Checker

A mini-project built with HTML, CSS, JavaScript, Python Flask and SQLite.

## Features
- User registration and login (passwords are hashed)
- Slab-based demo electricity bill calculator
- Monthly usage chart
- Simple next-month bill estimate
- Energy-saving suggestions
- Upload a bill image and attempt OCR extraction of units

## Requirements
- Python 3.9 or newer
- Internet connection for the Chart.js CDN (the rest of the app runs locally)
- Optional OCR: Tesseract OCR system application, plus Python packages in requirements.txt

## Run on Windows

1. Extract the ZIP file.
2. Open Command Prompt in the project folder.
3. Create a virtual environment:

   ```bash
   py -m venv venv
   venv\Scripts\activate
   ```

4. Install Python packages:

   ```bash
   pip install -r requirements.txt
   ```

5. Start the website:

   ```bash
   python app.py
   ```

6. Open this address in your browser:

   http://127.0.0.1:5000

7. Register a new account and log in.

## Optional OCR setup on Windows

The Python `pytesseract` package is only a wrapper. The Tesseract OCR application must also be installed separately.

1. Install Tesseract OCR for Windows.
2. If it is not automatically found, add its installation folder to Windows PATH.
3. Restart Command Prompt and run the Flask app again.
4. Upload a clear PNG/JPG/WEBP image of a bill.

OCR is best-effort. Bill layouts differ, so always verify the extracted unit value before saving it. This starter project accepts image uploads, not PDF bills.

## Demo tariff

The calculator currently uses these illustrative energy-charge slabs:
- First 50 units: ₹2/unit
- Next 50 units: ₹3/unit
- Next 100 units: ₹4/unit
- Above 200 units: ₹6/unit

These are NOT official KSEB or any other provider's current rates. Update the `SLABS` list in `app.py` and the matching `slabs` array in `static/script.js` to match the applicable tariff and billing method. Actual bills may include fixed charges, duties, taxes, subsidies, meter rent and other adjustments.

## Notes and limitations
- The prediction is a simple trend estimate using the latest two saved bill amounts. It is not an AI forecast.
- Each bill record is saved to a local SQLite database named `electricity.db`.
- This is a learning prototype. Before public deployment, add CSRF protection, stronger secret-key configuration, rate limiting, secure production hosting, file-content validation, and privacy controls.
