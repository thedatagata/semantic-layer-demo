"""Load providers dimension to S3"""
import dlt
import pandas as pd

@dlt.resource(write_disposition="replace", primary_key="provider_id")
def providers():
    """Load providers from mock data"""
    df = pd.read_parquet("mock_medspa_data/dim_providers.parquet")
    yield from df.to_dict('records')

if __name__ == "__main__":
    pipeline = dlt.pipeline(
        pipeline_name="medspa_providers",
        destination="filesystem",
        dataset_name="medspa_prod"
    )
    
    load_info = pipeline.run(providers())
    print(load_info)
    print(f"✓ Loaded providers to S3")