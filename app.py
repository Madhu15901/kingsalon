from flask import Flask, request, jsonify, render_template
import smtplib
import os
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask_cors import CORS
import requests as httpx

app = Flask(__name__)
CORS(app)

# ---- Google reviews config ----
GOOGLE_API_KEY = os.environ.get('GOOGLE_API_KEY', '')
# Optional: pin the exact place. Find it at https://developers.google.com/maps/documentation/places/web-service/place-id
GOOGLE_PLACE_ID = os.environ.get('GOOGLE_PLACE_ID', '')
PLACE_SEARCH_QUERY = 'King Professional Salon'
PLACE_SEARCH_LOCATION = {'lat': 12.9237, 'lng': 80.1898}  # near the salon

_reviews_cache = {'data': None, 'fetched_at': 0}
CACHE_TTL = 3600  # 1 hour


def _find_place_id():
    """Text Search (New) to resolve the place ID once."""
    url = 'https://places.googleapis.com/v1/places:searchText'
    headers = {
        'Content-Type': 'application/json',
        'X-Goog-Api-Key': GOOGLE_API_KEY,
        'X-Goog-FieldMask': 'places.id,places.displayName,places.rating,places.userRatingCount',
    }
    body = {'textQuery': PLACE_SEARCH_QUERY, 'locationBias': {'circle': {'center': PLACE_SEARCH_LOCATION, 'radius': 2000}}}
    r = httpx.post(url, headers=headers, json=body, timeout=10)
    r.raise_for_status()
    places = r.json().get('places') or []
    if not places:
        return None, None
    p = places[0]
    return p.get('id'), p.get('rating')


@app.route('/reviews')
def reviews():
    if not GOOGLE_API_KEY:
        return jsonify({'error': 'GOOGLE_API_KEY not configured'}), 503
    now = time.time()
    if _reviews_cache['data'] and now - _reviews_cache['fetched_at'] < CACHE_TTL:
        return jsonify(_reviews_cache['data'])

    place_id = GOOGLE_PLACE_ID
    summary = None
    try:
        if not place_id:
            found_id, rating = _find_place_id()
            if not found_id:
                return jsonify({'error': 'Place not found'}), 404
            place_id = found_id

        # Place Details (New) with reviews
        url = f'https://places.googleapis.com/v1/places/{place_id}'
        headers = {
            'X-Goog-Api-Key': GOOGLE_API_KEY,
            'X-Goog-FieldMask': 'displayName,rating,userRatingCount,googleMapsUri,reviews',
        }
        r = httpx.get(url, headers=headers, timeout=10)
        r.raise_for_status()
        p = r.json()
        summary = {
            'name': (p.get('displayName') or {}).get('text', ''),
            'rating': p.get('rating'),
            'total': p.get('userRatingCount'),
            'mapsUri': p.get('googleMapsUri'),
        }
        out_reviews = []
        for rev in p.get('reviews') or []:
            out_reviews.append({
                'author': (rev.get('authorAttribution') or {}).get('displayName', 'Google User'),
                'rating': rev.get('rating'),
                'text': rev.get('text', {}).get('text', ''),
                'relative_time': rev.get('relativePublishTimeDescription', ''),
            })
        payload = {'summary': summary, 'reviews': out_reviews}
        _reviews_cache['data'] = payload
        _reviews_cache['fetched_at'] = now
        return jsonify(payload)
    except httpx.RequestException as e:
        print('Reviews fetch error:', e)
        return jsonify({'error': 'Failed to fetch reviews'}), 502


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/send-email', methods=['POST'])
def send_email():
    data = request.get_json()

    name = data.get('name')
    email = data.get('email')
    phone = data.get('phone')
    service = data.get('service')
    date = data.get('date')
    time = data.get('time')

    sender_email = os.environ.get('SENDER_EMAIL', '')
    sender_password = os.environ.get('SENDER_PASSWORD', '')
    receiver_email = os.environ.get('RECEIVER_EMAIL', '')

    subject = f"New Appointment from {name}"
    body = f"""
    Name: {name}
    Email: {email}
    Phone: {phone}
    Service: {service}
    Date: {date}
    Time: {time}
    """
    confirmation_subject = "Appointment Confirmation - King Professional Salon"
    confirmation_body = f"""
    Hi {name},

    Your appointment for the following service has been confirmed:

    Service: {service}
    Date: {date}
    Time: {time}

    Thank you for choosing King Professional Salon!
    """

    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(sender_email, sender_password)

            # Email to salon
            msg = MIMEMultipart()
            msg['From'] = sender_email
            msg['To'] = receiver_email
            msg['Subject'] = subject
            msg.attach(MIMEText(body, 'plain'))
            server.send_message(msg)

            # Email to customer
            confirmation_msg = MIMEMultipart()
            confirmation_msg['From'] = sender_email
            confirmation_msg['To'] = email
            confirmation_msg['Subject'] = confirmation_subject
            confirmation_msg.attach(MIMEText(confirmation_body, 'plain'))
            server.send_message(confirmation_msg)

        return jsonify({'message': 'Email sent successfully'}), 200
    except Exception as e:
        print("Error sending email:", e)
        return jsonify({'message': 'Failed to send email'}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5050)
