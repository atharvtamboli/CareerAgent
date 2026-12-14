import {cpSync,mkdirSync,readFileSync,writeFileSync,existsSync} from "node:fs";
import {execFileSync} from "node:child_process";
import path from "node:path";

// Build only the public simulation. Never copy the authenticated workspace or proxy.
const root=path.resolve(".pages");
const put=(name,data)=>writeFileSync(path.join(root,name),data);
const read=name=>readFileSync(name,"utf8");
mkdirSync(root+"/app/alerts",{recursive:true});
for(const name of ["components","public","tsconfig.json","postcss.config.mjs","app/icon.svg","lib"]){
 cpSync(name,path.join(root,name),{recursive:true});
}
put("next.config.mjs",'export default {output:"export",basePath:"/CareerAgent",trailingSlash:true,images:{unoptimized:true}}');
put("package.json",JSON.stringify({name:"careeragent-pages",private:true}));
for(const css of ["app/globals.css","app/dashboard.css"])put(css,read(css).replaceAll('url("/','url("/CareerAgent/'));
put("app/layout.tsx",read("app/layout.tsx").split("export const dynamic")[0]+
  `export const metadata={title:"CareerAgent | JobBloom interactive demo"};
  export default function Layout({children}:{children:React.ReactNode}){
    return <html lang="en"><body><a className="skip" href="#main">Skip to content</a><nav className="career-nav" aria-label="Demo navigation">
    <a href="/CareerAgent/">CareerAgent · Interactive demo</a><a href="/CareerAgent/alerts/">Employers</a>
    <a href="https://github.com/atharvtamboli/CareerAgent/tree/main">Run the full app</a></nav><p role="note">Demo mode · Student profiles and matched jobs are synthetic.</p>{children}</body></html>
  }`);
put("lib/career-client.ts",read("lib/career-client.ts").split("export const demoClient:")[0]+
  'export const demoClient:CareerClient={async load(){return (await import("./mock-data")).sample}}');
put("lib/live-client.ts",read("lib/live-client.ts").split("export async function")[0]+
  'export async function matchFile(file:File,signal:AbortSignal):Promise<Matches>{throw new MatchError("Uploads require the local app.")}');
put("app/page.tsx",read("app/page.tsx").replace(/    if\(stage==="idle".*?return;\}/,"")
 .replace('router.push("/profile")','setProfile(true)').replace('? "CareerAgent"','? "Demo mode"'));
const journey=read("components/Journey.tsx");
const start=journey.indexOf("          <input");
const end=journey.indexOf("        </section>",start);
if(start<0||end<0)throw Error("Review upload scene before exporting");
put("components/Journey.tsx",journey.slice(0,start)+
 `<div className="dropzone" onDragOver={e=>e.preventDefault()} onDrop={e=>e.preventDefault()}>
 <div className="paper" aria-hidden="true"/><h2>Meet your pixel explorer</h2>
 <p>Try a fictional student profile</p>
 <button className="big-button" onClick={start}>Explore demo <ArrowRight/></button></div>
 <div className="flex justify-center"><Link className="demo-link" href="/alerts">Explore employers</Link></div>
 <p className="privacy">Demo only · Uploads and live matching require the local app.</p>`+journey.slice(end));
cpSync("../api/bloom/providers/employers.json",root+"/app/alerts/employers.json");
put("app/alerts/page.tsx",`"use client";
import {useState} from "react";
import directory from "./employers.json";
export default function Directory(){
 const [q,search]=useState("");
 const [college,setCollege]=useState("");
 const rows=Object.entries(directory).filter(([name])=>name.toLowerCase().includes(q.trim().toLowerCase()));
 return <main className="dashboard live-results"><h1>Employer directory</h1>
 <p>Explore employer sites and alumni. Live alerts require the local app.</p>
 <section className="sheet grid gap-3 my-4"><label>Find a company<input className="block w-full rounded border p-2 bg-white" type="search" value={q} onChange={e=>search(e.target.value)}/></label>
 <label>College for alumni search<input className="block w-full rounded border p-2 bg-white" value={college} onChange={e=>setCollege(e.target.value)}/></label></section>
 <p role="status">{rows.length} employers</p>
 {rows.map(([name,urls])=><article className="job green" key={name}><h2>{name}</h2><div className="flex gap-3 flex-wrap">
 {urls.map((url,i)=><a key={url} className="action primary" href={url} target="_blank" rel="noreferrer">Careers {i+1}</a>)}
 <a className="action" target="_blank" rel="noreferrer" href={"https://www.linkedin.com/search/results/people/?"+new URLSearchParams({keywords:name+" "+college})}>{college?"Find alumni":"Find people"}</a></div></article>)}</main>
}`);
execFileSync(process.execPath,[path.resolve("node_modules/next/dist/bin/next"),"build","--webpack"],{cwd:root,stdio:"inherit"});
if(!existsSync(root+"/out/index.html"))throw Error("No export");
put("out/.nojekyll","");
