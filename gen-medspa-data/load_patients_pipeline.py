"""Load patients dimension to S3"""
import dlt
import pandas as pd

@dlt.resource(write_disposition="replace", primary_key="patient_id")
def patients():
    """Load patients from mock data"""
    df = pd.read_parquet("mock_medspa_data/dim_patients.parquet")
    print(f"Loading {len(df):,} patients...")
    yield from df.to_dict('records')

if __name__ == "__main__":
    pipeline = dlt.pipeline(
        pipeline_name="medspa_patients",
        destination="filesystem",
        dataset_name="medspa_prod"
    )
    
    load_info = pipeline.run(patients())
    print(load_info)
    print(f"✓ Loaded patients to S3")