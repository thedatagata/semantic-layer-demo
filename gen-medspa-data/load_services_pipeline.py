"""Load services dimension to S3"""
import dlt
import pandas as pd

@dlt.resource(write_disposition="replace", primary_key="service_id")
def services():
    """Load services from mock data"""
    df = pd.read_parquet("mock_medspa_data/dim_services.parquet")
    yield from df.to_dict('records')

if __name__ == "__main__":
    pipeline = dlt.pipeline(
        pipeline_name="medspa_services",
        destination="filesystem",
        dataset_name="medspa_prod"
    )
    
    load_info = pipeline.run(services())
    print(load_info)
    print(f"✓ Loaded services to S3")