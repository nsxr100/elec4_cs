"""Run the same observable contracts against the current code and preserved baseline."""
import importlib.util
import json
from pathlib import Path
from folio.generator import TestGenerator, ValidationError
from folio.seed import seed_records


def main():
    spec=importlib.util.spec_from_file_location('baseline',Path('ai-slop/generator.py'))
    baseline=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    bank=seed_records()[:1]
    results=[]
    for name,count in [('valid one-item exam',1),('reject insufficient unique questions',2),('reject negative count',-1)]:
        row={'case':name}
        for version,operation in [('baseline',lambda:baseline.generate(bank,count)),('engineered',lambda:TestGenerator(bank).generate([{'topic':bank[0]['topic'],'easy':count,'medium':0,'hard':0}],1)[0]['questions'])]:
            try:
                output=operation()
                passed=count==1 and len(output)==1
            except ValidationError:
                passed=count!=1
            except Exception:
                passed=False
            row[version]='PASS' if passed else 'FAIL'
        results.append(row)
    Path('docs/comparison-results.json').write_text(json.dumps({'baseline_provenance':'Created now for comparison; not historic project evidence.','results':results},indent=2))
    print(json.dumps(results,indent=2))
    raise SystemExit(1 if any(r['engineered']!='PASS' for r in results) else 0)


if __name__=='__main__':
    main()
