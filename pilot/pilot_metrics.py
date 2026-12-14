"""Read-only aggregate pilot metrics for release and pricing decisions."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def summarize(root, monthly_cost=None):
    def collect(name,queries):
        path=root/name
        if not path.exists():
            return {key:None for key in queries}
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
            result={}
            for key,sql in queries.items():
                try:
                    result[key]=db.execute(sql).fetchone()[0]
                except sqlite3.OperationalError:
                    result[key]=None
            return result
    result=collect('career.sqlite',{'active_jobs':'SELECT count(*) FROM jobs WHERE active=1','healthy_sources':'SELECT count(*) FROM health WHERE error IS NULL','failed_sources':'SELECT count(*) FROM health WHERE error IS NOT NULL'})
    result.update(collect('profiles.sqlite',{'registered_students':'SELECT count(*) FROM accounts','confirmed_profiles':'SELECT count(*) FROM profiles WHERE confirmed=1','applications':'SELECT count(*) FROM applications','learning_plans':'SELECT count(*) FROM learning_plans'}))
    result.update(collect('search.sqlite',{'reserved_search_requests':'SELECT COALESCE(sum(count),0) FROM search_usage'}))
    result['estimated_monthly_cost_inr']=monthly_cost
    result['estimated_cost_per_registered_student_inr']=round(monthly_cost/result['registered_students'],2) if monthly_cost is not None and result['registered_students'] else None
    result['database_bytes']=sum((root/n).stat().st_size for n in ('career.sqlite','profiles.sqlite','search.sqlite') if (root/n).exists())
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--monthly-cost-inr',type=float)
    args=parser.parse_args()
    if args.monthly_cost_inr is not None and args.monthly_cost_inr<0:
        parser.error('Cost must be nonnegative.')
    print(json.dumps(summarize(Path(__file__).resolve().parents[1],args.monthly_cost_inr),indent=2))
