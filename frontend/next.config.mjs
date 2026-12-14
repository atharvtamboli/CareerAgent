import path from "node:path";
export default {
  poweredByHeader: false,
  turbopack: { root: path.resolve(process.cwd(), "..") },
  async rewrites() {
    const api = process.env.CAREER_API_ORIGIN || "http://127.0.0.1:8000";
    return [
      { source: "/rest/:path*", destination: api + "/api/v1/:path*" },
    ];
  },
  async redirects(){
    return Object.entries({"/home":"/matches","/applications":"/tracker","/calendar":"/agenda","/coach":"/practice","/privacy":"/studio/privacy","/gmail":"/studio/imports","/integrations":"/studio/imports","/calendar.ics":"/rest/me/calendar.ics"}).map(([source,destination])=>({source,destination,permanent:false}));
  }
};
