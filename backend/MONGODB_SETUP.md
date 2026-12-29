# MongoDB Setup Guide

Your DataMentor AI backend uses MongoDB for storing user accounts, conversations, datasets, and other data.

## Option 1: MongoDB Atlas (Recommended - Free Cloud Database)

### Why MongoDB Atlas?
- **Free tier available** - no local installation needed
- **Accessible from anywhere** - no need to keep a local server running
- **Easy setup** - takes 5 minutes
- **Scalable** - can handle production traffic

### Setup Steps:

1. **Create a Free Account:**
   - Go to: https://www.mongodb.com/cloud/atlas/register
   - Sign up with your email

2. **Create a Free Cluster:**
   - Click "Build a Database"
   - Select "Free" tier (M0)
   - Choose a region close to you (e.g., Mumbai, Singapore)
   - Cluster name: `datamentor`
   - Click "Create"

3. **Create Database User:**
   - Go to "Database Access" → "Add New Database User"
   - Username: `datamentor`
   - Password: (choose a strong password, save it!)
   - Database User Privileges: Read and write to any database
   - Click "Create User"

4. **Whitelist IP:**
   - Go to "Network Access" → "Add IP Address"
   - For testing: Select "Allow Access from Anywhere" (0.0.0.0/0)
   - Click "Confirm"

5. **Get Connection String:**
   - Go to "Database" → Click "Connect"
   - Select "Drivers"
   - Choose "Python"
   - Copy the connection string

6. **Update Config:**
   Open `backend/app/core/config.py` and update:
   ```python
   MONGODB_URI: str = "mongodb+srv://datamentor:YOUR_PASSWORD@datamentor.xxxxx.mongodb.net/datamentor?retryWrites=true&w=majority&appName=datamentor"
   ```

7. **Run Seed Script:**
   ```bash
   cd backend
   .venv/Scripts/python.exe -m app.db.seed_database
   ```

---

## Option 2: Local MongoDB Installation

### Windows Installation:

1. **Download MongoDB:**
   - Go to: https://www.mongodb.com/try/download/community
   - Download MongoDB Community Server for Windows
   - Run the installer

2. **Install as Service:**
   - During installation, select "Install MongoDB as a Service"
   - This will automatically start MongoDB when your computer boots

3. **Start MongoDB:**
   - Open Services (Win+R, type `services.msc`)
   - Find "MongoDB"
   - Right-click → Start

4. **Run Seed Script:**
   ```bash
   cd backend
   .venv/Scripts/python.exe -m app.db.seed_database
   ```

### Alternative: Start MongoDB Manually

```bash
# Navigate to MongoDB bin directory
cd "C:\Program Files\MongoDB\Server\7.0\bin"

# Start MongoDB
mongod --dbpath "C:\data\db"
```

---

## After MongoDB is Running:

Run the seed script to add the user account:

```bash
cd D:\Capstone\Datamentor-AI\Project\backend
.venv\Scripts\python.exe -m app.db.seed_database
```

This will create the admin user configured via `SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD` environment variables (never hardcoded in source control).

---

## Test Authentication

After seeding, you can test the authentication endpoints:

### Register Endpoint:
```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "password": "password123",
    "full_name": "Test User"
  }'
```

### Login Endpoint:
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=<ADMIN_EMAIL>&password=<ADMIN_PASSWORD>"
```

### Get Current User:
```bash
curl -X GET http://localhost:8000/api/v1/auth/me \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```
