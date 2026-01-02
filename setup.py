#!/usr/bin/env python3
"""
Setup script for Real Estate Scraper
Creates necessary directories and checks dependencies
"""

import os
import sys
import subprocess

def create_directories():
    """Create necessary directories"""
    directories = [
        'config',
        'data',
        'logs',
        'scrapers',
        'utils',
        'dashboard',
        'dashboard/templates',
        'dashboard/static'
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"✓ Created directory: {directory}")

def check_python_version():
    """Check if Python version is compatible"""
    if sys.version_info < (3, 8):
        print("❌ Python 3.8 or higher is required")
        sys.exit(1)
    print(f"✓ Python version: {sys.version.split()[0]}")

def install_dependencies():
    """Install required packages"""
    print("\nInstalling dependencies...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✓ All dependencies installed")
    except subprocess.CalledProcessError:
        print("❌ Failed to install dependencies")
        sys.exit(1)

def create_example_credentials():
    """Create example credentials file"""
    example_creds = """{
  "type": "service_account",
  "project_id": "your-project-id",
  "private_key_id": "your-private-key-id",
  "private_key": "-----BEGIN PRIVATE KEY-----\\nYOUR-PRIVATE-KEY\\n-----END PRIVATE KEY-----\\n",
  "client_email": "your-service-account@your-project.iam.gserviceaccount.com",
  "client_id": "your-client-id",
  "auth_uri": "https://accounts.google.com/o/oauth2/auth",
  "token_uri": "https://oauth2.googleapis.com/token",
  "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
  "client_x509_cert_url": "https://www.googleapis.com/robot/v1/metadata/x509/your-service-account%40your-project.iam.gserviceaccount.com"
}
"""
    
    example_path = 'config/credentials.example.json'
    with open(example_path, 'w') as f:
        f.write(example_creds)
    print(f"✓ Created example credentials file: {example_path}")

def create_init_files():
    """Create __init__.py files for packages"""
    packages = ['scrapers', 'utils', 'dashboard']
    
    for package in packages:
        init_file = os.path.join(package, '__init__.py')
        if not os.path.exists(init_file):
            with open(init_file, 'w') as f:
                f.write(f'"""\\n{package.capitalize()} package\\n"""\\n')
            print(f"✓ Created {init_file}")

def print_next_steps():
    """Print next steps for user"""
    print("\n" + "="*60)
    print("Setup Complete! 🎉")
    print("="*60)
    print("\nNext Steps:")
    print("\n1. Setup Google Sheets (Optional):")
    print("   - Go to https://console.cloud.google.com/")
    print("   - Create a project and enable Google Sheets API")
    print("   - Create service account credentials")
    print("   - Download JSON and save as: config/credentials.json")
    print("   - Use config/credentials.example.json as reference")
    
    print("\n2. Run the scraper:")
    print("   python main.py --sources all")
    
    print("\n3. Start the web dashboard:")
    print("   python dashboard/app.py")
    print("   Then open: http://localhost:5000")
    
    print("\n4. Check the README.md for detailed documentation")
    print("\n" + "="*60 + "\n")

def main():
    """Main setup function"""
    print("\n" + "="*60)
    print("Real Estate Scraper - Setup")
    print("="*60 + "\n")
    
    # Check Python version
    check_python_version()
    
    # Create directories
    print("\nCreating directories...")
    create_directories()
    
    # Create __init__.py files
    print("\nCreating package files...")
    create_init_files()
    
    # Create example credentials
    print("\nCreating example files...")
    create_example_credentials()
    
    # Install dependencies
    install_dependencies()
    
    # Print next steps
    print_next_steps()

if __name__ == '__main__':
    main()