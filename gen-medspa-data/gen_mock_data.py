"""Generate synthetic medspa data and save to mock_medspa_data/"""
from faker import Faker
import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta
import os

fake = Faker()
random.seed(42)
np.random.seed(42)

START_DATE = datetime(2023, 1, 1)
END_DATE = datetime(2024, 12, 31)

OUTPUT_DIR = "mock_medspa_data"

def ensure_output_dir():
    """Create output directory if it doesn't exist"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

def generate_services():
    """Generate services dimension"""
    return pd.DataFrame({
        'service_id': range(1, 26),
        'service_name': [
            'Botox', 'Dysport', 'Dermal Fillers - Juvederm', 'Dermal Fillers - Restylane',
            'Lip Filler', 'Chin Filler', 'Cheek Filler', 'PDO Thread Lift',
            'Laser Hair Removal - Small Area', 'Laser Hair Removal - Large Area',
            'Chemical Peel - Light', 'Chemical Peel - Medium', 'Chemical Peel - Deep',
            'Microneedling', 'RF Microneedling', 'Hydrafacial', 'Dermaplaning',
            'IPL Photofacial', 'CoolSculpting', 'Kybella',
            'PRP Facial', 'Tattoo Removal', 'Skin Tightening',
            'Vitamin B12 Shot', 'New Patient Consultation'
        ],
        'category': [
            'Injectables', 'Injectables', 'Injectables', 'Injectables',
            'Injectables', 'Injectables', 'Injectables', 'Injectables',
            'Laser', 'Laser',
            'Facial Treatment', 'Facial Treatment', 'Facial Treatment',
            'Facial Treatment', 'Facial Treatment', 'Facial Treatment', 'Facial Treatment',
            'Laser', 'Body Contouring', 'Body Contouring',
            'Facial Treatment', 'Laser', 'Body Contouring',
            'Wellness', 'Consultation'
        ],
        'base_price': [
            425, 400, 650, 625,
            550, 600, 700, 1400,
            150, 350,
            125, 250, 450,
            350, 650, 225, 175,
            400, 1800, 1200,
            500, 400, 900,
            50, 0
        ],
        'duration_minutes': [
            30, 30, 45, 45,
            30, 45, 45, 90,
            30, 60,
            45, 60, 75,
            60, 90, 60, 45,
            45, 60, 45,
            75, 45, 60,
            15, 30
        ]
    })

def generate_locations():
    """Generate locations dimension"""
    return pd.DataFrame({
        'location_id': range(1, 4),
        'location_name': ['Main - Uptown', 'Westside Clinic', 'Downtown Spa'],
        'city': ['Charlotte', 'Charlotte', 'Charlotte'],
        'state': ['NC', 'NC', 'NC'],
        'opened_date': ['2020-01-01', '2021-06-01', '2022-03-01']
    })

def generate_providers():
    """Generate providers dimension"""
    return pd.DataFrame({
        'provider_id': range(1, 8),
        'provider_name': [
            'Dr. Sarah Mitchell', 'Dr. James Park', 'Nurse Emily Johnson',
            'Nurse Michael Chen', 'Aesthetician Lisa Brown', 
            'Aesthetician David Martinez', 'Aesthetician Rachel Kim'
        ],
        'role': ['MD', 'MD', 'RN', 'RN', 'Aesthetician', 'Aesthetician', 'Aesthetician'],
        'specialties': [
            'Injectables,Facial Treatment', 'Injectables,Body Contouring',
            'Injectables,Laser', 'Laser,Wellness',
            'Facial Treatment', 'Facial Treatment,Laser', 'Facial Treatment'
        ]
    })

def generate_campaigns():
    """Generate marketing campaigns dimension"""
    return pd.DataFrame({
        'campaign_id': range(1, 25),
        'campaign_name': [
            'New Year New You 2023', 'Valentine\'s Day Special', 'Spring Refresh',
            'Summer Glow Package', 'Back to School Mom Special', 'Fall Facial Series',
            'Holiday Gift Cards 2023', 'New Patient Promo Q1',
            'Instagram Giveaway - March', 'Facebook Lead Gen - Botox',
            'Google Ads - Laser Hair Removal', 'Referral Rewards Program',
            'Email Newsletter - Monthly', 'Birthday Club Launch',
            'New Year New You 2024', 'Bridal Season Special',
            'Memorial Day Weekend', 'Summer Body Event 2024',
            'Teacher Appreciation', 'Autumn Anti-Aging',
            'Black Friday Sale', 'Holiday Party Prep',
            'Google Ads - CoolSculpting', 'TikTok Influencer Campaign'
        ],
        'channel': [
            'Email', 'Social', 'Email',
            'Email', 'Social', 'Email',
            'Email', 'Paid Search',
            'Social', 'Paid Social',
            'Paid Search', 'Referral',
            'Email', 'Email',
            'Email', 'Email',
            'Social', 'Email',
            'Email', 'Email',
            'Promotion', 'Social',
            'Paid Search', 'Paid Social'
        ],
        'start_date': [
            '2023-01-01', '2023-02-01', '2023-03-15',
            '2023-06-01', '2023-08-15', '2023-09-01',
            '2023-11-15', '2023-01-01',
            '2023-03-10', '2023-02-15',
            '2023-04-01', '2023-01-01',
            '2023-01-01', '2023-02-01',
            '2024-01-01', '2024-03-01',
            '2024-05-20', '2024-06-01',
            '2024-05-01', '2024-09-15',
            '2024-11-25', '2024-12-01',
            '2024-07-01', '2024-08-01'
        ],
        'end_date': [
            '2023-01-31', '2023-02-14', '2023-04-30',
            '2023-08-31', '2023-09-15', '2023-11-30',
            '2023-12-31', '2023-03-31',
            '2023-03-31', '2023-05-31',
            '2023-12-31', '2024-12-31',
            '2024-12-31', '2024-12-31',
            '2024-01-31', '2024-05-31',
            '2024-05-27', '2024-08-31',
            '2024-05-31', '2024-11-30',
            '2024-11-29', '2024-12-24',
            '2024-12-31', '2024-09-30'
        ],
        'budget': [
            8000, 3000, 5000,
            6000, 2500, 4000,
            10000, 12000,
            1500, 8000,
            15000, 0,
            3000, 2000,
            10000, 4000,
            2000, 7000,
            1000, 5000,
            8000, 3000,
            18000, 5000
        ],
        'discount_percent': [
            20, 15, 10,
            15, 20, 15,
            0, 25,
            0, 10,
            15, 0,
            0, 10,
            20, 15,
            10, 20,
            15, 10,
            25, 15,
            20, 0
        ]
    })

def generate_patients(num_patients=20000):
    """Generate patients dimension"""
    print(f"Generating {num_patients:,} patients...")
    patients = []
    
    for i in range(num_patients):
        days_offset = int(np.random.beta(2, 5) * 730)
        first_visit = START_DATE + timedelta(days=days_offset)
        
        age = int(np.random.normal(42, 12))
        age = max(21, min(75, age))
        
        patients.append({
            'patient_id': i + 1,
            'first_name': fake.first_name_female() if random.random() < 0.85 else fake.first_name_male(),
            'last_name': fake.last_name(),
            'email': fake.email(),
            'phone': fake.phone_number(),
            'date_of_birth': fake.date_of_birth(minimum_age=age, maximum_age=age).isoformat(),
            'gender': 'F' if random.random() < 0.85 else 'M',
            'zip_code': random.choice(['28202', '28203', '28204', '28205', '28206', 
                                        '28207', '28209', '28210', '28211', '28226']),
            'first_visit_date': first_visit.isoformat(),
            'referral_source': random.choices(
                ['Google Search', 'Instagram', 'Facebook', 'Referral - Friend', 
                 'Referral - Existing Patient', 'Yelp', 'Walk-in', 'Email Campaign',
                 'TikTok', 'Billboard', 'Radio'],
                weights=[25, 20, 15, 12, 10, 5, 3, 5, 3, 1, 1]
            )[0],
            'email_opt_in': random.random() < 0.75,
            'sms_opt_in': random.random() < 0.60
        })
    
    return pd.DataFrame(patients)

def generate_appointments(patients_df, services_df, campaigns_df):
    """Generate appointments fact table"""
    print("Generating appointments (this may take a few minutes)...")
    appointments = []
    appointment_id = 1
    
    campaigns_df['start_date'] = pd.to_datetime(campaigns_df['start_date'])
    campaigns_df['end_date'] = pd.to_datetime(campaigns_df['end_date'])
    
    total_patients = len(patients_df)
    for idx, (_, patient) in enumerate(patients_df.iterrows()):
        if idx % 2000 == 0:
            print(f"  Processing patient {idx:,}/{total_patients:,}...")
        
        patient_id = patient['patient_id']
        first_visit = pd.to_datetime(patient['first_visit_date'])
        
        is_regular = random.random() < 0.60
        num_visits = random.randint(3, 15) if is_regular else random.randint(1, 3)
        
        current_date = first_visit
        
        for visit_num in range(num_visits):
            if current_date > END_DATE:
                break
            
            # Service selection
            if visit_num == 0:
                service_id = 25  # Consultation
            else:
                if random.random() < 0.60:
                    service_id = random.choice([1, 2, 3, 4, 5, 6, 7, 8])
                elif random.random() < 0.30:
                    service_id = random.choice([11, 12, 13, 14, 15, 16, 17, 21])
                else:
                    service_id = random.choice(range(9, 25))
            
            status = random.choices(
                ['Completed', 'No-Show', 'Cancelled', 'Rescheduled'],
                weights=[87, 5, 6, 2]
            )[0]
            
            if status == 'Completed':
                base_price = services_df.loc[services_df['service_id'] == service_id, 'base_price'].values[0]
                discount = 0
                if random.random() < 0.25:
                    discount = random.choice([10, 15, 20, 25])
                
                final_price = base_price * (1 - discount / 100)
                
                units = 1
                if service_id in [1, 2]:
                    units = random.choices([1, 2, 3], weights=[50, 35, 15])[0]
                elif service_id in [9, 10]:
                    units = random.choices([1, 3, 6], weights=[30, 50, 20])[0]
                
                revenue = final_price * units
            else:
                revenue = 0
                discount = 0
                units = 1
            
            # Provider assignment
            service_category = services_df.loc[services_df['service_id'] == service_id, 'category'].values[0]
            if service_category == 'Injectables':
                provider_id = random.choice([1, 2, 3])
            elif service_category == 'Laser':
                provider_id = random.choice([3, 4, 6])
            else:
                provider_id = random.choice([5, 6, 7])
            
            location_id = random.choices([1, 2, 3], weights=[60, 25, 15])[0]
            
            # Campaign attribution
            campaign_id = None
            for _, camp in campaigns_df.iterrows():
                if camp['start_date'] <= current_date <= camp['end_date']:
                    if random.random() < 0.20:
                        campaign_id = int(camp['campaign_id'])
                        break
            
            appointments.append({
                'appointment_id': appointment_id,
                'patient_id': int(patient_id),
                'service_id': int(service_id),
                'appointment_date': current_date.date().isoformat(),
                'appointment_time': fake.time_object().isoformat(),
                'status': status,
                'provider_id': int(provider_id),
                'location_id': int(location_id),
                'campaign_id': campaign_id,
                'discount_percent': float(discount),
                'units_purchased': int(units),
                'revenue': round(float(revenue), 2)
            })
            
            appointment_id += 1
            
            days_until_next = random.randint(60, 180) if is_regular else random.randint(180, 365)
            current_date = current_date + timedelta(days=days_until_next)
    
    return pd.DataFrame(appointments)

def main():
    """Generate all data and save to mock_medspa_data/"""
    print("=" * 60)
    print("Generating Medspa Dataset")
    print("=" * 60)
    
    ensure_output_dir()
    
    # Generate dimensions
    print("\n1. Generating services...")
    services_df = generate_services()
    services_df.to_parquet(f"{OUTPUT_DIR}/dim_services.parquet", index=False)
    print(f"   ✓ Saved {len(services_df)} services")
    
    print("\n2. Generating locations...")
    locations_df = generate_locations()
    locations_df.to_parquet(f"{OUTPUT_DIR}/dim_locations.parquet", index=False)
    print(f"   ✓ Saved {len(locations_df)} locations")
    
    print("\n3. Generating providers...")
    providers_df = generate_providers()
    providers_df.to_parquet(f"{OUTPUT_DIR}/dim_providers.parquet", index=False)
    print(f"   ✓ Saved {len(providers_df)} providers")
    
    print("\n4. Generating campaigns...")
    campaigns_df = generate_campaigns()
    campaigns_df.to_parquet(f"{OUTPUT_DIR}/dim_campaigns.parquet", index=False)
    print(f"   ✓ Saved {len(campaigns_df)} campaigns")
    
    print("\n5. Generating patients...")
    patients_df = generate_patients(num_patients=20000)
    patients_df.to_parquet(f"{OUTPUT_DIR}/dim_patients.parquet", index=False)
    print(f"   ✓ Saved {len(patients_df):,} patients")
    
    print("\n6. Generating appointments...")
    appointments_df = generate_appointments(patients_df, services_df, campaigns_df)
    appointments_df.to_parquet(f"{OUTPUT_DIR}/fact_appointments.parquet", index=False)
    print(f"   ✓ Saved {len(appointments_df):,} appointments")
    
    # Summary stats
    print("\n" + "=" * 60)
    print("Dataset Summary")
    print("=" * 60)
    print(f"Patients:     {len(patients_df):,}")
    print(f"Appointments: {len(appointments_df):,}")
    print(f"Date Range:   {appointments_df['appointment_date'].min()} to {appointments_df['appointment_date'].max()}")
    print(f"Total Revenue: ${appointments_df['revenue'].sum():,.2f}")
    print(f"Avg Revenue per Completed Appt: ${appointments_df[appointments_df['revenue'] > 0]['revenue'].mean():,.2f}")
    
    completed = len(appointments_df[appointments_df['status'] == 'Completed'])
    print(f"Completion Rate: {completed / len(appointments_df) * 100:.1f}%")
    
    print(f"\n✅ All files saved to {OUTPUT_DIR}/")
    print("\nFiles created:")
    for file in os.listdir(OUTPUT_DIR):
        filepath = os.path.join(OUTPUT_DIR, file)
        size_mb = os.path.getsize(filepath) / (1024 * 1024)
        print(f"  - {file} ({size_mb:.2f} MB)")

if __name__ == "__main__":
    main()