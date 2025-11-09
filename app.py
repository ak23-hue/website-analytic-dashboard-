from flask import Flask, render_template, request, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta, timezone
import json
import uuid
import hashlib
import user_agents
from sqlalchemy import func, desc

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///analytics.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Custom Jinja2 filter for number formatting
@app.template_filter('intcomma')
def intcomma_filter(value):
    """Format numbers with commas (1,000,000)"""
    if value is None:
        return "0"
    try:
        return f"{int(value):,}"
    except (ValueError, TypeError):
        return str(value)

# Database Models
class Website(db.Model):
    id = db.Column(db.String(36), primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    url = db.Column(db.String(500), nullable=False)
    tracking_code = db.Column(db.String(50), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    sessions = db.relationship('Session', backref='website', lazy=True)
    page_views = db.relationship('PageView', backref='website', lazy=True)
    events = db.relationship('Event', backref='website', lazy=True)

class Session(db.Model):
    id = db.Column(db.String(36), primary_key=True)
    website_id = db.Column(db.String(36), db.ForeignKey('website.id'), nullable=False)
    visitor_id = db.Column(db.String(50), nullable=False)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    country = db.Column(db.String(100))
    city = db.Column(db.String(100))
    region = db.Column(db.String(100))
    browser = db.Column(db.String(100))
    browser_version = db.Column(db.String(50))
    os = db.Column(db.String(100))
    device = db.Column(db.String(100))
    device_type = db.Column(db.String(50))  # mobile, desktop, tablet
    screen_resolution = db.Column(db.String(50))
    language = db.Column(db.String(50))
    referrer = db.Column(db.Text)
    landing_page = db.Column(db.Text)
    start_time = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    end_time = db.Column(db.DateTime)
    duration = db.Column(db.Integer)  # in seconds

class PageView(db.Model):
    id = db.Column(db.String(36), primary_key=True)
    website_id = db.Column(db.String(36), db.ForeignKey('website.id'), nullable=False)
    session_id = db.Column(db.String(36), db.ForeignKey('session.id'), nullable=False)
    url = db.Column(db.Text, nullable=False)
    title = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    time_on_page = db.Column(db.Integer)  # in seconds

class Event(db.Model):
    id = db.Column(db.String(36), primary_key=True)
    website_id = db.Column(db.String(36), db.ForeignKey('website.id'), nullable=False)
    session_id = db.Column(db.String(36), db.ForeignKey('session.id'), nullable=False)
    event_type = db.Column(db.String(100), nullable=False)  # click, form_submit, purchase, etc.
    event_value = db.Column(db.Text)
    element = db.Column(db.Text)
    url = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

# Analytics Engine
class AnalyticsEngine:
    @staticmethod
    def create_website(name, url):
        """Register a new website for tracking"""
        website_id = str(uuid.uuid4())
        tracking_code = hashlib.md5(f"{website_id}{datetime.now(timezone.utc)}".encode()).hexdigest()[:20]
        
        website = Website(
            id=website_id,
            name=name,
            url=url,
            tracking_code=tracking_code
        )
        
        db.session.add(website)
        db.session.commit()
        
        return website
    
    @staticmethod
    def track_page_view(tracking_code, data):
        """Track a page view"""
        website = Website.query.filter_by(tracking_code=tracking_code).first()
        if not website:
            return None
        
        # Get or create session
        session_id = data.get('session_id')
        if not session_id:
            session_id = str(uuid.uuid4())
        
        session = Session.query.filter_by(id=session_id, website_id=website.id).first()
        if not session:
            session = AnalyticsEngine._create_session(website.id, session_id, data)
        
        # Create page view
        page_view = PageView(
            id=str(uuid.uuid4()),
            website_id=website.id,
            session_id=session.id,
            url=data.get('url', ''),
            title=data.get('title', ''),
            time_on_page=data.get('time_on_page', 0)
        )
        
        db.session.add(page_view)
        db.session.commit()
        
        return session.id
    
    @staticmethod
    def _create_session(website_id, session_id, data):
        """Create a new session"""
        user_agent_str = data.get('user_agent', '')
        ua = user_agents.parse(user_agent_str)
        
        session = Session(
            id=session_id,
            website_id=website_id,
            visitor_id=data.get('visitor_id', str(uuid.uuid4())),
            ip_address=data.get('ip_address', ''),
            user_agent=user_agent_str,
            country=data.get('country', 'Unknown'),
            city=data.get('city', 'Unknown'),
            browser=ua.browser.family,
            browser_version=ua.browser.version_string,
            os=ua.os.family,
            device=ua.device.family,
            device_type='mobile' if ua.is_mobile else 'tablet' if ua.is_tablet else 'desktop',
            screen_resolution=data.get('screen_resolution', ''),
            language=data.get('language', ''),
            referrer=data.get('referrer', ''),
            landing_page=data.get('url', '')
        )
        
        db.session.add(session)
        return session
    
    @staticmethod
    def get_website_stats(website_id, days=30):
        """Get comprehensive analytics for a website"""
        # Check if we have any data at all
        has_any_data = Session.query.filter_by(website_id=website_id).first() is not None
        
        if not has_any_data:
            return {
                'total_visitors': 0,
                'total_pageviews': 0,
                'bounce_rate': 0,
                'avg_session_duration': 0,
                'traffic_sources': {},
                'top_countries': [],
                'device_breakdown': {},
                'popular_pages': [],
                'time_period': f"Last {days} days",
                'has_data': False
            }
        
        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(days=days)
        
        # Basic metrics
        total_visitors = Session.query.filter(
            Session.website_id == website_id,
            Session.start_time >= start_date
        ).count()
        
        total_pageviews = PageView.query.filter(
            PageView.website_id == website_id,
            PageView.timestamp >= start_date
        ).count()
        
        # Bounce rate (sessions with only 1 pageview)
        single_page_sessions = db.session.query(Session.id).join(PageView).filter(
            Session.website_id == website_id,
            Session.start_time >= start_date
        ).group_by(Session.id).having(func.count(PageView.id) == 1).count()
        
        total_sessions = Session.query.filter(
            Session.website_id == website_id,
            Session.start_time >= start_date
        ).count()
        
        bounce_rate = (single_page_sessions / total_sessions * 100) if total_sessions > 0 else 0
        
        # Average session duration
        avg_duration = db.session.query(func.avg(Session.duration)).filter(
            Session.website_id == website_id,
            Session.start_time >= start_date,
            Session.duration.isnot(None)
        ).scalar() or 0
        
        # Traffic sources
        traffic_sources = db.session.query(
            func.lower(Session.referrer),
            func.count(Session.id)
        ).filter(
            Session.website_id == website_id,
            Session.start_time >= start_date
        ).group_by(func.lower(Session.referrer)).all()
        
        # Geographic data
        top_countries = db.session.query(
            Session.country,
            func.count(Session.id)
        ).filter(
            Session.website_id == website_id,
            Session.start_time >= start_date,
            Session.country != 'Unknown'
        ).group_by(Session.country).order_by(desc(func.count(Session.id))).limit(10).all()
        
        # Device breakdown
        device_breakdown = db.session.query(
            Session.device_type,
            func.count(Session.id)
        ).filter(
            Session.website_id == website_id,
            Session.start_time >= start_date
        ).group_by(Session.device_type).all()
        
        # Popular pages
        popular_pages = db.session.query(
            PageView.url,
            func.count(PageView.id)
        ).filter(
            PageView.website_id == website_id,
            PageView.timestamp >= start_date
        ).group_by(PageView.url).order_by(desc(func.count(PageView.id))).limit(10).all()
        
        stats = {
            'total_visitors': total_visitors,
            'total_pageviews': total_pageviews,
            'bounce_rate': round(bounce_rate, 1),
            'avg_session_duration': round(avg_duration, 1),
            'traffic_sources': dict(traffic_sources),
            'top_countries': [{'country': c[0], 'visitors': c[1]} for c in top_countries],
            'device_breakdown': dict(device_breakdown),
            'popular_pages': [{'url': p[0], 'views': p[1]} for p in popular_pages],
            'time_period': f"Last {days} days",
            'has_data': True
        }
        
        return stats

# Initialize database
with app.app_context():
    db.create_all()

analytics_engine = AnalyticsEngine()

# Routes
@app.route('/')
def index():
    return render_template('setup.html')

@app.route('/dashboard/<tracking_code>')
def dashboard(tracking_code):
    website = Website.query.filter_by(tracking_code=tracking_code).first()
    if not website:
        return "Website not found", 404
    
    stats = analytics_engine.get_website_stats(website.id)
    return render_template('dashboard.html', website=website, stats=stats)

@app.route('/setup', methods=['GET', 'POST'])
def setup():
    if request.method == 'POST':
        name = request.form.get('website_name')
        url = request.form.get('website_url')
        
        if not name or not url:
            return "Please provide both website name and URL", 400
        
        website = analytics_engine.create_website(name, url)
        return render_template('embed_code.html', website=website)
    
    return render_template('setup.html')

@app.route('/track/<tracking_code>', methods=['POST'])
def track(tracking_code):
    """Endpoint for the tracking script to send data"""
    try:
        data = request.get_json()
        session_id = analytics_engine.track_page_view(tracking_code, data)
        
        return jsonify({
            'status': 'success',
            'session_id': session_id
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/stats/<tracking_code>')
def api_stats(tracking_code):
    website = Website.query.filter_by(tracking_code=tracking_code).first()
    if not website:
        return jsonify({'error': 'Website not found'}), 404
    
    days = request.args.get('days', 30, type=int)
    stats = analytics_engine.get_website_stats(website.id, days)
    
    return jsonify(stats)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)