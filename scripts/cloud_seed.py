"""Dedicated Supabase TEST project seeding. Normal app never loads the admin seed key."""
import os
import tempfile
import json
from pathlib import Path
import requests
from dotenv import load_dotenv
from folio.repository import LocalRepository
from scripts.seed import seed, PASSWORD


def main():
    load_dotenv()
    url=os.getenv('SUPABASE_URL','').rstrip('/')
    secret=os.getenv('SUPABASE_SEED_SECRET')
    if os.getenv('SEED_CONFIRM')!='DEDICATED_TEST_PROJECT' or not url.startswith('https://') or not secret:
        raise SystemExit('Set SUPABASE_URL, SUPABASE_SEED_SECRET and SEED_CONFIRM=DEDICATED_TEST_PROJECT locally. Use only a dedicated test project.')
    headers={'apikey':secret,'Authorization':'Bearer '+secret,'Content-Type':'application/json','Prefer':'return=representation'}
    def call(method,path,data=None):
        response=requests.request(method,url+path,headers=headers,json=data,timeout=20)
        if not response.ok:
            raise RuntimeError('Cloud seed request failed; inspect schema/migrations and your dedicated test project. No secrets are printed.')
        return response.json() if response.content else None
    users=[]
    for page in range(1,1000):
        result=call('GET',f'/auth/v1/admin/users?page={page}&per_page=100')['users']
        users.extend(result)
        if len(result)<100:break
    with tempfile.TemporaryDirectory() as directory:
        repo=LocalRepository(Path(directory)/'seed.sqlite')
        seed(repo)
        with repo.connect() as db:
            data={}
            for table,payload in db.execute('select collection,payload from documents'):
                data.setdefault(table,[]).append(json.loads(payload))
        remap={}
        for profile in data['profiles']:
            user=next((u for u in users if u['email']==profile['email']),None)
            if not user:
                response=call('POST','/auth/v1/admin/users',{'email':profile['email'],'password':PASSWORD,'email_confirm':True,'user_metadata':{'name':profile['name']}})
                user=response.get('user',response)
            remap[profile['id']]=user['id']
            call('PATCH','/rest/v1/folio_profiles?id=eq.'+user['id'],{'role':profile['role']})
        for table in ('questions','blueprints','exams','pipeline_runs'):
            # Existing owners are left intact, making reruns safe and avoiding duplicate banks.
            for profile in data['profiles']:
                owner=remap[profile['id']]
                if call('GET',f'/rest/v1/folio_{table}?owner_id=eq.{owner}&select=id&limit=1'):
                    continue
                rows=[{k:v for k,v in row.items() if k != 'password_hash'} for row in data.get(table,[]) if row['owner_id']==profile['id']]
                for row in rows:row['owner_id']=owner
                if rows:call('POST','/rest/v1/folio_'+table,rows)
    print('Seed completed. Verify all role/table counts in your dedicated test project. Existing passwords were not changed.')


if __name__=='__main__':main()
