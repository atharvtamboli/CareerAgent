export type Tier = "green" | "yellow" | "red" | "review";
export type SkillState = "known" | "quick" | "long" | "unknown";
export type Skill = { name: string; state: SkillState; evidence: string };
export type Job = {
  id: string;
  title: string;
  company: string;
  location: string;
  type: string;
  tier: Tier;
  reason: string;
  skills: string[];
  required: string[];
  preferred: string[];
  eligibility: "met" | "review";
  freshness: string;
  description: string;
};
export type Task = { title: string; hours: number; resource: string; skill: string };
export type Project = {
  title: string;
  difficulty: string;
  hours: number;
  description: string;
  milestones: string[];
  deliverable: string;
  jobIds: string[];
  skills: string[];
};
export type Plan = {
  jobId: string;
  prerequisites: string;
  tasks: Task[];
  project: Project;
};
export type CareerData = { skills: Skill[]; jobs: Job[]; plans: Plan[] };
