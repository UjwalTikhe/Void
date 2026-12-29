"""
Seed script to add initial user to the database.
Run this with: python -m app.db.seed_database
"""
import asyncio
import os
import sys
from pathlib import Path

# Add the parent directory to sys.path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from motor.motor_asyncio import AsyncIOMotorClient
from app.db.repositories.user_repository import UserRepository, UserModel
from app.core.security import hash_password
from app.core.config import settings


async def seed_database():
    """Seed the database with initial data."""
    try:
        # Connect to MongoDB
        client = AsyncIOMotorClient(settings.MONGODB_URI)
        db = client[settings.MONGODB_DB_NAME]
        
        await client.admin.command('ping')
        print("Connected to MongoDB")
        
        # Initialize user repository
        user_repo = UserRepository(db)
        
        admin_email = os.getenv("SEED_ADMIN_EMAIL", "").strip()
        admin_password = os.getenv("SEED_ADMIN_PASSWORD", "")
        admin_name = os.getenv("SEED_ADMIN_NAME", "Admin User").strip()
        if not admin_email or not admin_password:
            raise ValueError(
                "Set SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD environment variables before running seed_database."
            )

        # Check if user already exists
        existing_user = await user_repo.find_by_email(admin_email)
        if existing_user:
            print(f"User {admin_email} already exists")
            print(f"   Email: {existing_user.email}")
            print(f"   Name: {existing_user.full_name}")
            print(f"   Role: {existing_user.role}")
        else:
            # Create the user
            user = UserModel(
                email=admin_email,
                hashed_password=hash_password(admin_password),
                full_name=admin_name,
                role="admin",  # Make this user an admin
                is_active=True,
                expertise_level="expert",
                preferred_language="en"
            )
            
            created_user = await user_repo.create(user)
            print("User created successfully:")
            print(f"   Email: {created_user.email}")
            print(f"   Name: {created_user.full_name}")
            print(f"   Role: {created_user.role}")
            print(f"   Expertise Level: {created_user.expertise_level}")
        
        print("\nDatabase seeding completed!")
        
    except Exception as e:
        print(f"Error seeding database: {e}")
        raise
    finally:
        if client:
            client.close()
            print("Database connection closed")


if __name__ == "__main__":
    asyncio.run(seed_database())
