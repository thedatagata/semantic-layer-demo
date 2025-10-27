"""Load locations dimension to S3"""
import dlt
import pandas as pd

@dlt.resource(write_disposition="replace", primary_key="location_id")
def locations():
    """Load locations from mock data"""
    df = pd.read_parquet("mock_medspa_data/dim_locations.parquet")
    yield from df.to_dict('records')

if __name__ == "__main__":
    pipeline = dlt.pipeline(
        pipeline_name="medspa_locations",
        destination="filesystem",
        dataset_name="medspa_prod"
    )
    
    load_info = pipeline.run(locations())
    print(load_info)
    print(f"✓ Loaded locations to S3")