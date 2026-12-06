"""Small curated public reference catalog; links checked 2026-12-07."""
RESOURCES = {
    'Python': {'id':'python-tutorial','title':'Python tutorial','url':'https://docs.python.org/3/tutorial/index.html','provider':'Python documentation','level':'Programming experience','hours':4,'prerequisite':'Basic programming'},
    'SQL': {'id':'postgresql-sql','title':'The SQL language','url':'https://www.postgresql.org/docs/current/tutorial-sql.html','provider':'PostgreSQL documentation','level':'Introductory','hours':3,'prerequisite':'Basic computer skills'},
    'Git': {'id':'pro-git','title':'Pro Git: Getting started and Git basics','url':'https://git-scm.com/book/en/v2.html','provider':'Pro Git','level':'Introductory','hours':3,'prerequisite':'Basic command line'},
}

# Official learning pages reviewed on 7 December 2026. Hours are estimates
# for the first practice session, not total course duration.
for skill, slug, title, url, provider, prerequisite in (
    ('JavaScript','mdn-web','Learn web development','https://developer.mozilla.org/en-US/docs/Learn_web_development','MDN','Basic computer skills'),
    ('React','react-quickstart','React Quick Start','https://react.dev/learn','React','JavaScript basics'),
    ('Docker','docker-learn','Docker Learn','https://docs.docker.com/learn/','Docker','Command line basics'),
    ('TypeScript','typescript-handbook','TypeScript Handbook','https://www.typescriptlang.org/docs/handbook/intro.html','TypeScript','JavaScript basics'),
    ('Kubernetes','kubernetes-tutorials','Kubernetes tutorials','https://kubernetes.io/docs/tutorials/','Kubernetes','Containers'),
    ('PyTorch','pytorch-tutorials','PyTorch tutorials','https://docs.pytorch.org/tutorials/','PyTorch','Python basics'),
    ('Power BI','power-bi-training','Power BI learning','https://learn.microsoft.com/en-us/training/powerplatform/power-bi','Microsoft Learn','Spreadsheet basics'),
    ('MATLAB','matlab-onramp','MATLAB Onramp','https://www.mathworks.com/learn/tutorials/matlab-onramp.html','MathWorks','Basic mathematics'),
):
    RESOURCES[skill]={'id':slug,'title':title,'url':url,'provider':provider,'level':'Introductory','hours':3,'prerequisite':prerequisite}

