import pandas as pd
from io import StringIO

async def parse_csv(file):
    content = await file.read()
    try:
        text = content.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = content.decode('latin-1', errors='replace')
    if not text.strip():
        return []
    df = pd.read_csv(StringIO(text))
    df = df.replace({pd.NA: None, float('nan'): None})
    return df.where(pd.notnull(df), None).to_dict('records')