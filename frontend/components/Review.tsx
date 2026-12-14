"use client";
import {useState} from "react";
import {useRouter} from "next/navigation";
import type {Matches} from "@/lib/live-client";
export function Review({draft}:{draft:Matches}){
 const router=useRouter();
 const [error,setError]=useState("");
 const [busy,setBusy]=useState(false);
 return <main id="main" className="review-sheet"><h1>Review your profile</h1>
 <p>Check every suggestion. Remove anything you cannot support with evidence.</p>
 {draft.pages_without_text.length>0&&<p role="alert">No selectable text on pages {draft.pages_without_text.join(", ")}</p>}
 <form onSubmit={async e=>{
 e.preventDefault();
 const fields=Object.fromEntries(new FormData(e.currentTarget));
 setBusy(true);
 try{
 const res=await fetch("/rest/me/profile",{method:"PUT",headers:{"Content-Type":"application/json","X-Career-Request":"1"},body:JSON.stringify({fields,confirm:true})});
 if(!res.ok)throw new Error((await res.json()).detail||"Check your profile details");
 router.push("/matches");
 }catch(e){setError(String(e));setBusy(false)}
 }}>
 {Object.entries({skills:"",roles:"",year:"",...draft.fields}).map(([name,value])=><label key={name}>{name.replaceAll("_"," ")}<textarea name={name} defaultValue={value}/></label>)}
 <label><input type="checkbox" required/> I confirm these details are accurate.</label>
 {error&&<p role="alert">{error}</p>}<button disabled={busy}>{busy?"Saving…":"Confirm profile"}</button></form></main>
}
