import os, math, secrets, string, io, hmac, hashlib, smtplib, logging
from datetime import datetime
from functools import wraps
from email.message import EmailMessage
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash
import firebase_admin
from firebase_admin import credentials, firestore
import qrcode

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, '.env'))
app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'replace-this-secret-before-deployment')
CANCEL_BEFORE_MINUTES = int(os.getenv('CANCEL_BEFORE_MINUTES', '30'))
RAZORPAY_KEY_ID = os.getenv('RAZORPAY_KEY_ID', '').strip()
RAZORPAY_KEY_SECRET = os.getenv('RAZORPAY_KEY_SECRET', '').strip()
SMTP_HOST = os.getenv('SMTP_HOST', '').strip(); SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
SMTP_USERNAME = os.getenv('SMTP_USERNAME', '').strip(); SMTP_PASSWORD = os.getenv('SMTP_PASSWORD', '').strip()
SMTP_FROM = os.getenv('SMTP_FROM', SMTP_USERNAME).strip()
TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID', '').strip(); TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN', '').strip(); TWILIO_FROM_NUMBER = os.getenv('TWILIO_FROM_NUMBER', '').strip()

# Firebase credentials are kept outside source code. Put your downloaded service-account
# JSON in this project folder or set FIREBASE_CREDENTIALS to its full path in .env.
credential_path = os.getenv('FIREBASE_CREDENTIALS', os.path.join(BASE_DIR, 'serviceAccountKey.json'))
if not firebase_admin._apps:
    if not os.path.isfile(credential_path):
        raise RuntimeError('Firebase service-account JSON not found. Download it from Firebase Console > Project settings > Service accounts, place it in this folder as serviceAccountKey.json, or set FIREBASE_CREDENTIALS in .env.')
    firebase_admin.initialize_app(credentials.Certificate(credential_path))
db = firestore.client()

COLLECTIONS = {'users':'users', 'slots':'parking_slots', 'bookings':'bookings', 'payments':'payments', 'events':'parking_events', 'meta':'app_metadata'}
def col(name): return db.collection(COLLECTIONS[name])
def now_s(): return datetime.now().isoformat(timespec='minutes')
def as_dict(doc):
    d = doc.to_dict() or {}; d['id'] = int(d.get('id', doc.id)) if str(d.get('id', doc.id)).isdigit() else d.get('id', doc.id); return d
def all_docs(name): return [as_dict(x) for x in col(name).stream()]
def get_doc(name, doc_id):
    snap = col(name).document(str(doc_id)).get()
    return as_dict(snap) if snap.exists else None
def save_doc(name, doc_id, data): col(name).document(str(doc_id)).set(data, merge=True)
def delete_doc(name, doc_id): col(name).document(str(doc_id)).delete()
def next_id(name):
    ref = col('meta').document('counters')
    transaction = db.transaction()
    @firestore.transactional
    def increment(tx):
        snap = ref.get(transaction=tx); values = snap.to_dict() or {}; n = int(values.get(name, 0)) + 1
        values[name] = n; tx.set(ref, values, merge=True); return n
    return increment(transaction)
def find_one(name, key, value):
    for item in all_docs(name):
        if item.get(key) == value: return item
    return None
def get_user(user_id): return get_doc('users', user_id)
def get_slot(slot_id): return get_doc('slots', slot_id)
def get_booking(booking_id): return get_doc('bookings', booking_id)
def get_payment_for_booking(booking_id):
    items = [p for p in all_docs('payments') if str(p.get('booking_id')) == str(booking_id)]
    items.sort(key=lambda x: int(x.get('id', 0)), reverse=True)
    return items[0] if items else None
def update_payment_for_booking(booking_id, updates):
    p = get_payment_for_booking(booking_id)
    if p: p.update(updates); save_doc('payments', p['id'], p)
    else:
        pid = next_id('payments'); save_doc('payments', pid, {'id':pid, 'booking_id':int(booking_id), 'amount':0, 'method':'Demo', 'status':'Pending', 'transaction_ref':'', **updates})
def init_db():
    # Seed default slots and demonstration accounts only if absent.
    slots = all_docs('slots')
    if not slots:
        for i in range(1,7):
            sid=next_id('slots'); save_doc('slots',sid,{'id':sid,'slot_number':f'A{i:02}','vehicle_type':'Two-wheeler','status':'Available','hourly_rate':10.0,'zone':'A'})
        for i in range(1,7):
            sid=next_id('slots'); save_doc('slots',sid,{'id':sid,'slot_number':f'B{i:02}','vehicle_type':'Four-wheeler','status':'Available','hourly_rate':30.0,'zone':'B'})
    if not find_one('users','username','admin'):
        uid=next_id('users'); save_doc('users',uid,{'id':uid,'full_name':'System Admin','email':'admin@example.com','username':'admin','password_hash':generate_password_hash('Admin@123'),'role':'admin','phone':'','created_at':now_s()})
    if not find_one('users','username','demo'):
        uid=next_id('users'); save_doc('users',uid,{'id':uid,'full_name':'Demo User','email':'demo@example.com','username':'demo','password_hash':generate_password_hash('User@123'),'role':'user','phone':'','created_at':now_s()})

def send_alert(user, subject, message):
    if not user: return
    email=(user.get('email') or '').strip(); phone=(user.get('phone') or '').strip()
    if email and SMTP_HOST and SMTP_FROM:
        try:
            msg=EmailMessage(); msg['Subject']=subject; msg['From']=SMTP_FROM; msg['To']=email; msg.set_content(message)
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
                server.starttls()
                if SMTP_USERNAME: server.login(SMTP_USERNAME, SMTP_PASSWORD)
                server.send_message(msg)
        except Exception: app.logger.exception('Email notification failed')
    if phone and TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_FROM_NUMBER:
        try:
            from twilio.rest import Client
            Client(TWILIO_ACCOUNT_SID,TWILIO_AUTH_TOKEN).messages.create(body=f'{subject}: {message}',from_=TWILIO_FROM_NUMBER,to=phone)
        except Exception: app.logger.exception('SMS notification failed')
def get_current_user(): return get_user(session.get('user_id')) if session.get('user_id') else None
def get_booking_for_user(booking_id):
    b=get_booking(booking_id)
    if not b or str(b.get('user_id')) != str(session.get('user_id')): return None
    slot=get_slot(b.get('slot_id')) or {}; user=get_user(b.get('user_id')) or {}
    return {**b,'slot_number':slot.get('slot_number','?'),'hourly_rate':slot.get('hourly_rate',0),'email':user.get('email',''),'phone':user.get('phone',''),'full_name':user.get('full_name','')}
def login_required(fn):
    @wraps(fn)
    def wrapped(*args,**kwargs):
        if not session.get('user_id'):
            flash('Please log in to continue.','warning'); return redirect(url_for('login'))
        return fn(*args,**kwargs)
    return wrapped
def admin_required(fn):
    @wraps(fn)
    def wrapped(*args,**kwargs):
        if not session.get('user_id'): return redirect(url_for('login'))
        if session.get('role')!='admin': flash('Administrator access is required.','danger'); return redirect(url_for('dashboard'))
        return fn(*args,**kwargs)
    return wrapped
def parse_time(value):
    try: return datetime.fromisoformat(value)
    except (TypeError,ValueError): return None
def fee_for(start,end,rate): return round(max(1,math.ceil((end-start).total_seconds()/3600))*float(rate),2)
def booking_conflict(slot_id,start_s,end_s):
    for b in all_docs('bookings'):
        if str(b.get('slot_id'))==str(slot_id) and b.get('status') in ('Confirmed','Active') and b.get('start_time','')<end_s and b.get('end_time','')>start_s: return True
    return False
def get_slots_with_live_status():
    slots=all_docs('slots'); bookings=all_docs('bookings')
    for s in slots:
        related=[b for b in bookings if str(b.get('slot_id'))==str(s['id'])]
        if s.get('status')=='Maintenance': pass
        elif any(b.get('status')=='Active' for b in related): s['status']='Occupied'
        elif any(b.get('status')=='Confirmed' for b in related): s['status']='Reserved'
    return sorted(slots,key=lambda s:s.get('slot_number',''))

@app.route('/')
def home(): return render_template('home.html',slots=get_slots_with_live_status())
@app.route('/register',methods=['GET','POST'])
def register():
    if request.method=='POST':
        full_name=request.form.get('full_name','').strip(); email=request.form.get('email','').strip().lower(); username=request.form.get('username','').strip(); password=request.form.get('password',''); phone=request.form.get('phone','').strip()
        if not all([full_name,email,username,password]) or len(password)<8:
            flash('Fill all required fields. Password must be at least 8 characters.','danger'); return render_template('register.html')
        if find_one('users','username',username) or find_one('users','email',email): flash('Email or username already exists.','danger')
        else:
            uid=next_id('users'); save_doc('users',uid,{'id':uid,'full_name':full_name,'email':email,'username':username,'password_hash':generate_password_hash(password),'role':'user','phone':phone,'created_at':now_s()})
            flash('Registration successful. Please log in.','success'); return redirect(url_for('login'))
    return render_template('register.html')
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        user=find_one('users','username',request.form.get('username','').strip())
        if user and check_password_hash(user.get('password_hash',''),request.form.get('password','')):
            session.clear(); session['user_id']=user['id']; session['username']=user['username']; session['full_name']=user['full_name']; session['role']=user['role']
            return redirect(url_for('admin_dashboard' if user['role']=='admin' else 'dashboard'))
        flash('Invalid username or password.','danger')
    return render_template('login.html')
@app.route('/logout')
def logout(): session.clear(); flash('You have been logged out.','info'); return redirect(url_for('home'))
@app.route('/dashboard')
@login_required
def dashboard():
    slots=get_slots_with_live_status(); bookings=[]
    for b in all_docs('bookings'):
        if str(b.get('user_id'))==str(session['user_id']):
            s=get_slot(b.get('slot_id')) or {}; p=get_payment_for_booking(b['id']) or {}
            bookings.append({**b,'slot_number':s.get('slot_number','?'),'hourly_rate':s.get('hourly_rate',0),'payment_status':p.get('status','Pending')})
    bookings.sort(key=lambda x:int(x.get('id',0)),reverse=True)
    return render_template('dashboard.html',slots=slots,bookings=bookings)
@app.route('/book/<int:slot_id>',methods=['GET','POST'])
@login_required
def book(slot_id):
    slot=get_slot(slot_id)
    if not slot: flash('Parking slot not found.','danger'); return redirect(url_for('dashboard'))
    if request.method=='POST':
        start=parse_time(request.form.get('start_time')); end=parse_time(request.form.get('end_time')); now=datetime.now()
        if not start or not end or start<=now or end<=start:
            flash('Choose a future entry time and an exit time after entry.','danger'); return render_template('book.html',slot=slot)
        start_s,end_s=start.isoformat(timespec='minutes'),end.isoformat(timespec='minutes')
        if slot.get('status')=='Maintenance' or booking_conflict(slot_id,start_s,end_s):
            flash('This slot is unavailable for the selected time. Choose another slot/time.','danger'); return render_template('book.html',slot=slot)
        reference='PK-'+''.join(secrets.choice(string.ascii_uppercase+string.digits) for _ in range(8)); estimated=fee_for(start,end,slot['hourly_rate']); bid=next_id('bookings')
        save_doc('bookings',bid,{'id':bid,'reference':reference,'user_id':int(session['user_id']),'slot_id':int(slot_id),'start_time':start_s,'end_time':end_s,'actual_entry':None,'actual_exit':None,'status':'Confirmed','estimated_fee':estimated,'final_fee':None,'created_at':now_s()})
        pid=next_id('payments'); save_doc('payments',pid,{'id':pid,'booking_id':bid,'amount':estimated,'method':'Demo','status':'Pending','transaction_ref':'DEMO-'+reference})
        send_alert(get_current_user(),'Parking booking confirmed',f"Booking {reference} for slot {slot['slot_number']} is confirmed. Estimated fee: ₹{estimated:.2f}.")
        flash(f'Booking confirmed! Reference: {reference}. Estimated fee: ₹{estimated:.2f}. QR ticket is available in your dashboard.','success'); return redirect(url_for('dashboard'))
    return render_template('book.html',slot=slot)
@app.route('/cancel/<int:booking_id>',methods=['POST'])
@login_required
def cancel_booking(booking_id):
    b=get_booking_for_user(booking_id)
    if not b: flash('Booking not found.','danger')
    elif b.get('status')!='Confirmed': flash('Only confirmed bookings can be cancelled.','warning')
    else:
        start=parse_time(b.get('start_time'))
        if start and (start-datetime.now()).total_seconds()<CANCEL_BEFORE_MINUTES*60: flash(f'Bookings can only be cancelled at least {CANCEL_BEFORE_MINUTES} minutes before entry.','warning')
        else:
            b['status']='Cancelled'; save_doc('bookings',booking_id,b); update_payment_for_booking(booking_id,{'status':'Cancelled'})
            send_alert(get_current_user(),'Parking booking cancelled',f"Booking {b['reference']} has been cancelled."); flash('Booking cancelled successfully.','success')
    return redirect(url_for('dashboard'))
@app.route('/admin')
@admin_required
def admin_dashboard():
    slots=sorted(all_docs('slots'),key=lambda x:x.get('slot_number','')); users=all_docs('users'); bookings=[]; payments=all_docs('payments')
    stats={'slots':len(slots),'available':sum(1 for s in get_slots_with_live_status() if s.get('status')=='Available'),'occupied':sum(1 for s in get_slots_with_live_status() if s.get('status')=='Occupied'),'users':sum(1 for u in users if u.get('role')=='user'),'active':sum(1 for b in all_docs('bookings') if b.get('status') in ('Confirmed','Active')),'revenue':sum(float(b.get('final_fee') or 0) for b in all_docs('bookings') if b.get('status')=='Completed' and any(p.get('booking_id')==b['id'] and p.get('status') in ('Paid','Paid (Demo)') for p in payments))}
    for b in all_docs('bookings'):
        u=get_user(b.get('user_id')) or {}; s=get_slot(b.get('slot_id')) or {}; bookings.append({**b,'username':u.get('username','?'),'slot_number':s.get('slot_number','?')})
    bookings.sort(key=lambda x:int(x.get('id',0)),reverse=True)
    users=[{k:u.get(k) for k in ('id','full_name','email','username','role','phone','created_at')} for u in users]; users.sort(key=lambda x:int(x.get('id',0)))
    return render_template('admin.html',stats=stats,bookings=bookings[:100],slots=slots,users=users)
@app.route('/admin/slots/add',methods=['POST'])
@admin_required
def add_slot():
    number=request.form.get('slot_number','').strip().upper(); vehicle=request.form.get('vehicle_type',''); zone=request.form.get('zone','A').strip() or 'A'
    try:
        rate=float(request.form.get('hourly_rate','0'))
        if not number or vehicle not in ('Two-wheeler','Four-wheeler') or rate<=0 or find_one('slots','slot_number',number): raise ValueError()
        sid=next_id('slots'); save_doc('slots',sid,{'id':sid,'slot_number':number,'vehicle_type':vehicle,'status':'Available','hourly_rate':rate,'zone':zone}); flash('Parking slot added.','success')
    except ValueError: flash('Invalid details or slot number already exists.','danger')
    return redirect(url_for('admin_dashboard'))
@app.route('/admin/slots/<int:slot_id>/status',methods=['POST'])
@admin_required
def update_slot(slot_id):
    status=request.form.get('status'); s=get_slot(slot_id)
    if status not in ('Available','Occupied','Reserved','Maintenance') or not s: flash('Invalid slot status.','danger')
    else: s['status']=status; save_doc('slots',slot_id,s); flash('Slot status updated.','success')
    return redirect(url_for('admin_dashboard'))
@app.route('/admin/slots/<int:slot_id>/delete',methods=['POST'])
@admin_required
def delete_slot(slot_id):
    active=any(str(b.get('slot_id'))==str(slot_id) and b.get('status') in ('Confirmed','Active') for b in all_docs('bookings'))
    history=any(str(b.get('slot_id'))==str(slot_id) for b in all_docs('bookings'))
    if active: flash('Cannot delete a slot with active bookings.','warning')
    elif history: flash('Slot has booking history and cannot be deleted.','danger')
    else: delete_doc('slots',slot_id); flash('Slot deleted.','success')
    return redirect(url_for('admin_dashboard'))
@app.route('/admin/bookings/<int:booking_id>/complete',methods=['POST'])
@admin_required
def complete_booking(booking_id):
    b=get_booking(booking_id); s=get_slot(b.get('slot_id')) if b else None
    if b and s and b.get('status') in ('Confirmed','Active'):
        start=parse_time(b.get('actual_entry') or b.get('start_time')); end=parse_time(b.get('actual_exit')) or datetime.now(); final=fee_for(start,end,s['hourly_rate']) if start else float(b.get('estimated_fee',0))
        b.update({'status':'Completed','actual_exit':end.isoformat(timespec='minutes'),'final_fee':final}); save_doc('bookings',booking_id,b); update_payment_for_booking(booking_id,{'amount':final,'status':'Pending'})
        send_alert(get_user(b['user_id']),'Final parking fee calculated',f"Booking {b['reference']} is complete. Final fee: ₹{final:.2f}. Please pay from your dashboard."); flash(f'Booking completed. Automatically calculated final fee: ₹{final:.2f}. Payment is now available.','success')
    else: flash('Booking cannot be completed.','warning')
    return redirect(url_for('admin_dashboard'))
@app.route('/booking/<int:booking_id>/qr')
@login_required
def booking_qr(booking_id):
    b=get_booking_for_user(booking_id)
    if not b: return 'Booking not found',404
    ticket=f"SMART PARKING TICKET\nReference: {b['reference']}\nSlot: {b['slot_number']}\nEntry: {b['start_time']}\nExit: {b['end_time']}\nEstimated fee: INR {float(b['estimated_fee']):.2f}\nShow this QR ticket to parking staff."
    output=io.BytesIO(); qrcode.make(ticket).save(output,format='PNG'); output.seek(0); return send_file(output,mimetype='image/png',download_name=f"{b['reference']}.png")
@app.route('/booking/<int:booking_id>/check-in',methods=['POST'])
@login_required
def booking_check_in(booking_id):
    b=get_booking_for_user(booking_id)
    if not b or b.get('status')!='Confirmed': flash('This booking cannot be checked in.','warning'); return redirect(url_for('dashboard'))
    now=datetime.now(); planned=parse_time(b.get('start_time'))
    if planned and now<planned: flash('Check-in is available at or after the reserved entry time.','warning'); return redirect(url_for('dashboard'))
    b.update({'status':'Active','actual_entry':now.isoformat(timespec='minutes')}); save_doc('bookings',booking_id,b); send_alert(get_current_user(),'Parking check-in recorded',f"Check-in recorded for {b['reference']} at {now:%Y-%m-%d %H:%M}."); flash('Check-in recorded. Your final fee will be calculated automatically at checkout.','success'); return redirect(url_for('dashboard'))
@app.route('/booking/<int:booking_id>/check-out',methods=['POST'])
@login_required
def booking_check_out(booking_id):
    b=get_booking_for_user(booking_id)
    if not b or b.get('status')!='Active': flash('Only an active booking can be checked out.','warning'); return redirect(url_for('dashboard'))
    s=get_slot(b['slot_id']) or {}; start=parse_time(b.get('actual_entry') or b.get('start_time')); end=datetime.now(); final=fee_for(start,end,s.get('hourly_rate',0))
    b.update({'status':'Completed','actual_exit':end.isoformat(timespec='minutes'),'final_fee':final}); save_doc('bookings',booking_id,b); update_payment_for_booking(booking_id,{'amount':final,'status':'Pending'})
    send_alert(get_current_user(),'Parking checkout complete',f"Booking {b['reference']} checked out. Final fee: ₹{final:.2f}. Please pay online from your dashboard."); flash(f'Checkout complete. Final fee calculated from actual parking duration: ₹{final:.2f}.','success'); return redirect(url_for('dashboard'))
@app.route('/booking/<int:booking_id>/pay',methods=['POST'])
@login_required
def pay_booking(booking_id):
    b=get_booking_for_user(booking_id)
    if not b or b.get('status') not in ('Completed','Confirmed','Active'): flash('Booking not found or payment is not available.','danger'); return redirect(url_for('dashboard'))
    p=get_payment_for_booking(booking_id)
    if p and p.get('status') in ('Paid','Paid (Demo)'): flash('This booking is already marked as paid.','info'); return redirect(url_for('dashboard'))
    amount=float(b.get('final_fee') if b.get('final_fee') is not None else b.get('estimated_fee',0))
    if RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET:
        try:
            import razorpay
            client=razorpay.Client(auth=(RAZORPAY_KEY_ID,RAZORPAY_KEY_SECRET)); order=client.order.create({'amount':int(round(amount*100)),'currency':'INR','receipt':b['reference']})
            return render_template('payment.html',booking=b,amount=amount,order_id=order['id'],key_id=RAZORPAY_KEY_ID)
        except Exception: app.logger.exception('Could not create Razorpay order'); flash('Online payment could not be started. Check Razorpay settings.','danger'); return redirect(url_for('dashboard'))
    update_payment_for_booking(booking_id,{'amount':amount,'method':'Demo simulation','status':'Paid (Demo)','transaction_ref':'DEMO-'+secrets.token_hex(6).upper()})
    send_alert(get_current_user(),'Demo payment recorded',f"Demo payment of ₹{amount:.2f} recorded for booking {b['reference']}. No money was charged."); flash('Demo payment recorded; no real money was charged. Add Razorpay test/live keys for actual online checkout.','warning'); return redirect(url_for('dashboard'))
@app.route('/payment/verify',methods=['POST'])
@login_required
def verify_payment():
    booking_id=request.form.get('booking_id',type=int); b=get_booking_for_user(booking_id) if booking_id else None; order_id=request.form.get('razorpay_order_id',''); payment_id=request.form.get('razorpay_payment_id',''); signature=request.form.get('razorpay_signature','')
    expected=hmac.new(RAZORPAY_KEY_SECRET.encode(),f'{order_id}|{payment_id}'.encode(),hashlib.sha256).hexdigest() if RAZORPAY_KEY_SECRET else ''
    if not b or not all([RAZORPAY_KEY_ID,RAZORPAY_KEY_SECRET,order_id,payment_id,signature]) or not hmac.compare_digest(expected,signature): flash('Payment verification failed. Please contact the administrator if money was deducted.','danger'); return redirect(url_for('dashboard'))
    amount=float(b.get('final_fee') if b.get('final_fee') is not None else b.get('estimated_fee',0)); update_payment_for_booking(booking_id,{'amount':amount,'method':'Razorpay','status':'Paid','transaction_ref':payment_id}); send_alert(get_current_user(),'Payment successful',f"Payment of ₹{amount:.2f} received for booking {b['reference']}. Transaction: {payment_id}."); flash('Online payment verified successfully.','success'); return redirect(url_for('dashboard'))
@app.route('/profile')
@login_required
def profile():
    u=get_user(session['user_id']); return render_template('profile.html',user={k:u.get(k) for k in ('id','full_name','email','username','role','phone','created_at')})
@app.route('/api/sensor',methods=['POST'])
def sensor_api():
    expected=os.getenv('SENSOR_API_KEY')
    if expected and request.headers.get('X-API-Key')!=expected: return {'error':'Unauthorized'},401
    data=request.get_json(silent=True) or {}; number=data.get('slot_number'); occupied=data.get('occupied')
    if not number or not isinstance(occupied,bool): return {'error':'Expected slot_number and boolean occupied'},400
    s=find_one('slots','slot_number',number)
    if not s: return {'error':'Unknown slot'},404
    status='Occupied' if occupied else 'Available'
    if not occupied and any(str(b.get('slot_id'))==str(s['id']) and b.get('status')=='Confirmed' and b.get('start_time','')>now_s() for b in all_docs('bookings')): status='Reserved'
    s['status']=status; save_doc('slots',s['id'],s); eid=next_id('events'); save_doc('events',eid,{'id':eid,'sensor_id':str(data.get('sensor_id','simulation')),'slot_id':s['id'],'occupancy_status':status,'event_time':now_s()})
    return {'ok':True,'slot_number':number,'status':status},200
@app.route('/simulate-sensor',methods=['POST'])
@admin_required
def simulate_sensor():
    number=request.form.get('slot_number'); occupied=request.form.get('occupied')=='yes'; s=find_one('slots','slot_number',number)
    if s:
        status='Occupied' if occupied else 'Available'; s['status']=status; save_doc('slots',s['id'],s); eid=next_id('events'); save_doc('events',eid,{'id':eid,'sensor_id':'manual-demo','slot_id':s['id'],'occupancy_status':status,'event_time':now_s()}); flash(f'Sensor simulation updated {number} to {status}.','success')
    else: flash('Slot not found.','danger')
    return redirect(url_for('admin_dashboard'))

init_db()
if __name__=='__main__': app.run(debug=os.getenv('FLASK_DEBUG','0')=='1',host='127.0.0.1',port=int(os.getenv('PORT','5000')))
