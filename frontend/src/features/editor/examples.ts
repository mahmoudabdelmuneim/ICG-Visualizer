import precedence from '../../../../examples/precedence.c?raw';
import branches from '../../../../examples/branches.c?raw';
import loops from '../../../../examples/loops.c?raw';
import commonExpression from '../../../../examples/common-expression.c?raw';
import functions from '../../../../examples/functions.c?raw';
import shortCircuit from '../../../../examples/short-circuit.c?raw';

export const examples = [
  { id: 'precedence', label: 'Operator precedence', source: precedence },
  { id: 'branches', label: 'Branches and φ functions', source: branches },
  { id: 'loops', label: 'Loop, break, and continue', source: loops },
  { id: 'common-expression', label: 'Repeated expression', source: commonExpression },
  { id: 'functions', label: 'Function calls and types', source: functions },
  { id: 'short-circuit', label: 'Short-circuit evaluation', source: shortCircuit },
];

export const starterSource = 'x = a + b * c;\n';
