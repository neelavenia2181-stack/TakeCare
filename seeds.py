from app import create_app
from extensions import db, bcrypt
from models import User

app = create_app()

with app.app_context():
    db.create_all()
    
    # Check if admin exists
    admin_user = User.query.filter_by(username='admin').first()
    if not admin_user:
        hashed_password = bcrypt.generate_password_hash('admin').decode('utf-8')
        admin = User(username='admin', email='admin@takecare.com', password_hash=hashed_password, role='admin')
        db.session.add(admin)
        db.session.commit()
        print("Admin user created with username 'admin' and password 'admin'")
    else:
        print("Admin user already exists.")
