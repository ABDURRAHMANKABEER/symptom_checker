# 🩺 Dr. UMMI: AI Symptom Checker

AI-powered health assistant built to support **SDG #3: Good Health & Well-being**.  
Dr. UMMI helps users understand possible health conditions from their symptoms, provides safe self-care tips, and encourages consulting a medical professional.

---

## 🌍 Live Demo
🔗 [live Link](http://mkaboul.pythonanywhere.com/login) 

---

## ✨ Features
- 🩺 **AI Symptom Checker** – Enter symptoms, get AI-powered suggestions.  
- 📜 **Symptom History** – Track past checks with results.  
- 💳 **Pricing Plans** – Free, Premium, Pro with **Paystack integration**.  
- 🔒 **Authentication** – Register/Login with secure password hashing.  
- ⚡ **User-Friendly UI** – Clean responsive design with navbar & footer.  
- 🌍 Built for **SDG #3: Good Health & Well-being**.  

---

## 🛠️ Tech Stack
**Frontend:** HTML, CSS, Jinja2 (Flask templates)  
**Backend:** Flask (Python)  
**Database:** MySQL  
**Payments:** Paystack API  
**AI:** OpenRouter (GPT models)  
**Hosting:** (Add where you’ll host: PythonAnywhere / Vercel / etc.)  

---

## 🚀 Installation & Setup

1. Clone the repo:
```bash
git clone https://github.com/your-username/ai-symptom-checker.git
cd ai-symptom-checker
```

2. Create and activate a virtual environment:
```bash
python -m venv venv
source venv/bin/activate   # Mac/Linux
venv\Scripts\activate    # Windows
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Create a `.env` file in the root folder:
```env
SECRET_KEY=your-secret
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=yourpassword
DB_NAME=symptom_checker
DB_PORT=3306

PAYSTACK_PUBLIC_KEY=your-paystack-public
PAYSTACK_SECRET_KEY=your-paystack-secret

OPENROUTER_API_KEY=your-openrouter-key
```

5. Run database migrations (ensure `users` and `symptom_history` tables exist).

6. Run the app:
```bash
python app.py
```

7. Open in browser:
```
http://127.0.0.1:5000/
```

---

## 📸 Screenshots

### 🔑 Login & Register
![Login Screenshot](screenshots/login.JPG)

### 🩺 Symptom Checker
![Checker Screenshot](screenshots/home.JPG)

### 📜 History Page
![History Screenshot](screenshots/history.JPG)

### 💳 Pricing Plans
![Pricing Screenshot](screenshots/pricing.JPG)

*(Add actual screenshots to a `/screenshots` folder in repo)*

---

## 💡 Future Improvements
- 📱 Mobile optimization  
- 🌐 Multilingual support (English, Hausa, Yoruba, etc.)  
- 🔗 Connect with real doctors for teleconsultation  
- 📊 Analytics dashboard for clinics  

---

## 👥 Team
- **Abdurrahman Kabir** – Frontend/UI, and Backend & AI

---

## 📜 License
MIT License – free to use and modify.

---

⚠️ **Disclaimer:** This app provides AI-generated suggestions and is *not* a substitute for professional medical advice. Always consult a qualified healthcare provider.
