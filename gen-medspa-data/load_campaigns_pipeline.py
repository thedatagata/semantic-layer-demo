"""Load campaigns dimension to S3"""
import dlt
import pandas as pd

@dlt.resource(write_disposition="replace", primary_key="campaign_id")
def campaigns():
    """Load campaigns from mock data"""
    df = pd.read_parquet("mock_medspa_data/dim_campaigns.parquet")
    yield from df.to_dict('records')

if __name__ == "__main__":
    pipeline = dlt.pipeline(
        pipeline_name="medspa_campaigns",
        destination="filesystem",
        dataset_name="medspa_prod"
    )
    
    load_info = pipeline.run(campaigns())
    print(load_info)
    print(f"✓ Loaded campaigns to S3")