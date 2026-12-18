import { ArrowRight, Braces } from 'lucide-react';
import { methods } from '../../representations';
import type { Method } from '../../representations';
import './selection.css';

function HeroDiagram() {
  return (
    <div className="hero-diagram" role="img" aria-label="Source x equals a plus b times c. The expression tree groups multiplication below addition.">
      <div className="diagram-source">
        <div className="diagram-caption"><Braces size={13} /> C SOURCE</div>
        <div className="diagram-code"><b>x</b> = <span>a</span> <i>+</i> <span>b</span> <i>*</i> <span>c</span>;</div>
      </div>
      <div className="diagram-link"><ArrowRight size={19} /></div>
      <div className="diagram-tree">
        <div className="diagram-caption tree-caption">EXPRESSION TREE</div>
        <span className="tree-edge tree-edge-one" /><span className="tree-edge tree-edge-two" />
        <span className="tree-edge tree-edge-three" /><span className="tree-edge tree-edge-four" />
        <span className="tree-node tree-plus">+</span><span className="tree-node tree-a">a</span>
        <span className="tree-node tree-times">*</span><span className="tree-node tree-b">b</span><span className="tree-node tree-c">c</span>
      </div>
    </div>
  );
}

export function MethodSelector({ onSelect }: { onSelect: (method: Method) => void }) {
  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <h1>From C source to<br /> <span>intermediate code.</span></h1>
          <p>Follow expressions, variable versions, and control flow through six compiler representations.</p>
        </div>
        <HeroDiagram />
      </section>
      <section className="method-section" aria-labelledby="methods-title">
        <h2 id="methods-title">Choose a representation</h2>
        <div className="method-grid">
          {methods.map((method) => (
            <button key={method.id} type="button" className={`method-card tone-${method.id}`} onClick={() => onSelect(method)}>
              <span className="method-card-top">
                <span className="method-icon"><method.icon size={21} strokeWidth={1.8} aria-hidden="true" /></span>
                <span className="method-abbreviation">{method.abbreviation}</span>
                <ArrowRight className="method-arrow" size={17} aria-hidden="true" />
              </span>
              <span className="method-name">{method.name}</span>
              <span className="method-description">{method.description}</span>
            </button>
          ))}
        </div>
      </section>
    </>
  );
}
