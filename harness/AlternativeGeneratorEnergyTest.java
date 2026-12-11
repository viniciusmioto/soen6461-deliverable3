package padl.alternativeVisitor.energy;

import padl.alternativeVisitor.JavaAlternativelyPatterenedGenerator;
import padl.kernel.ICodeLevelModel;
import padl.kernel.impl.AbstractModel;

/** Alternative Visitor: traversal in the visitor, instanceof dispatch, no reflection. */
public class AlternativeGeneratorEnergyTest extends AbstractGeneratorEnergyTest {

	@Override
	protected String variant() {
		return "alternative";
	}

	@Override
	protected String generateOnce(final ICodeLevelModel aModel) {
		final JavaAlternativelyPatterenedGenerator generator =
			new JavaAlternativelyPatterenedGenerator();
		((AbstractModel) aModel).generateAlternative(generator);
		return generator.getCode();
	}
}
