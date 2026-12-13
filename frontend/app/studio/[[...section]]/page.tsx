import Workspace from "../workspace";

export default async function Page({params}:{params:Promise<{section?:string[]}>}) {
 const {section=[]}=await params;
 return <Workspace key={JSON.stringify(section)} section={section}/>;
}
