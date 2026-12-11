package padl.alternativeVisitor.energy;

import padl.kernel.ICodeLevelModel;
import padl.visitor.repository.JavaGenerator;

/** Original Visitor: traversal in the model, reflective dispatch in Constituent.accept. */
public class OriginalGeneratorEnergyTest extends AbstractGeneratorEnergyTest {

	@Override
	protected String variant() {
		return "original";
	}

	@Override
	protected String generateOnce(final ICodeLevelModel aModel) {
		final JavaGenerator generator = new JavaGenerator();
		aModel.generate(generator);
		return generator.getCode();
	}
}
