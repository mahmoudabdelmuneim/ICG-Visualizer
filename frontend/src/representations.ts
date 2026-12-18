import { ArrowRightLeft, GitBranch, ListOrdered, ListTree, Network, Workflow } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { Representation } from './services/compiler';

export interface Method {
  id: Representation;
  name: string;
  abbreviation: string;
  description: string;
  icon: LucideIcon;
}

export const methods: Method[] = [
  { id: 'tac', name: 'Three Address Code', abbreviation: 'TAC', icon: ListOrdered,
    description: 'Break a complex expression into one operation per instruction.' },
  { id: 'ssa', name: 'Static Single Assignment', abbreviation: 'SSA', icon: GitBranch,
    description: 'Give each assignment its own variable version and merge paths with φ.' },
  { id: 'postfix', name: 'Postfix Code', abbreviation: 'RPN', icon: ArrowRightLeft,
    description: 'Move operators after their operands to make evaluation order explicit.' },
  { id: 'ast', name: 'Syntax Tree', abbreviation: 'AST', icon: ListTree,
    description: 'See how C expressions and statements fit together in a tree.' },
  { id: 'dag', name: 'Directed Acyclic Graph', abbreviation: 'DAG', icon: Network,
    description: 'Spot repeated expressions that share the same computed value.' },
  { id: 'cfg', name: 'Control Flow Graph', abbreviation: 'CFG', icon: Workflow,
    description: 'Trace execution through basic blocks, branches, and loops.' },
];
