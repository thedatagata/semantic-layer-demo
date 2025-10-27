"""Load appointments fact table to S3"""
import dlt
import pandas as pd

@dlt.resource(write_disposition="replace", primary_key="appointment_id")
def appointments():
    """Load appointments from mock data"""
    df = pd.read_parquet("mock_medspa_data/fact_appointments.parquet")
    print(f"Loading {len(df):,} appointments...")
    print(f"Total revenue: ${df['revenue'].sum():,.2f}")
    
    # Load in chunks for better performance
    chunk_size = 10000
    for i in range(0, len(df), chunk_size):
        chunk = df.iloc[i:i+chunk_size]
        yield from chunk.to_dict('records')
        if (i + chunk_size) % 50000 == 0:
            print(f"  Processed {i + chunk_size:,} records...")

if __name__ == "__main__":
    pipeline = dlt.pipeline(
        pipeline_name="medspa_appointments",
        destination="filesystem",
        dataset_name="medspa_prod"
    )
    
    load_info = pipeline.run(appointments())
    print(load_info)
    print(f"✓ Loaded appointments to S3")