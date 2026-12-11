package padl.alternativeVisitor.energy;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HexFormat;

import org.junit.BeforeClass;
import org.junit.Test;

import padl.creator.classfile.CompleteClassFileCreator;
import padl.kernel.ICodeLevelModel;
import padl.kernel.exception.CreationException;
import padl.kernel.impl.Factory;

/**
 * Energy measurement of one generator (SOEN 6461, Deliverable 3).
 *
 * Based on AlternativelyPatternedVisitorTest from the alternative-visitor module
 * of Ptidej PR 521 (https://github.com/ptidejteam/ptidej-Ptidej/pull/521), and
 * meant to be placed in that module. It builds the same model, then runs K
 * generations, each with a new generator, and records the start and end time of
 * this generation window. One JVM runs one subclass, i.e. one generator.
 *
 * System properties:
 *   d3.iterations  K, number of generations in the window (default 1)
 *   d3.pauseMs     idle pause before and after the window (default 2000)
 *   d3.out         result file (default: none, stdout only)
 */
public abstract class AbstractGeneratorEnergyTest {

	/** Same model as the PR 521 test; relative to alternative-visitor/. */
	private static final String CLASS_PATH =
		"../PADL Creator ClassFile/target/test-classes/topLevelEntities/swing 1.3.1/";

	private static ICodeLevelModel codeLevelModel;
	private static long modelStartNs;
	private static long modelEndNs;

	/** Keeps the JIT from treating the generated code as dead. */
	private static volatile long blackhole;

	/** Variant name written in the results ("original" or "alternative"). */
	protected abstract String variant();

	/** Runs one generation with a new generator and returns the generated code. */
	protected abstract String generateOnce(ICodeLevelModel aModel);

	@BeforeClass
	public static void createModel() {
		modelStartNs = epochNanos();
		codeLevelModel = Factory.getInstance().createCodeLevelModel("");
		try {
			codeLevelModel.create(
				new CompleteClassFileCreator(new String[] { CLASS_PATH }, true));
		}
		catch (final CreationException e) {
			fail("Could not create the code-level model: " + e.getMessage());
		}
		modelEndNs = epochNanos();
		assertTrue(
			"Model should contain at least one top-level entity",
			codeLevelModel.getNumberOfTopLevelEntities() > 0);
	}

	@Test
	public void generateRepeatedly() throws Exception {
		final int iterations = Integer.getInteger("d3.iterations", 1);
		final long pauseMs = Long.getLong("d3.pauseMs", 2000L);
		final long[] iterationNs = new long[iterations];

		Thread.sleep(pauseMs);

		final long genStartNs = epochNanos();
		String first = null;
		for (int i = 0; i < iterations; i++) {
			final long t0 = System.nanoTime();
			final String code = this.generateOnce(codeLevelModel);
			iterationNs[i] = System.nanoTime() - t0;
			if (first == null) {
				first = code;
			}
			else {
				// Same output length in every generation (SHA-256 of the first one is reported).
				assertEquals("Output changed between iterations",
					first.length(), code.length());
			}
			blackhole += code.length() + code.hashCode();
		}
		final long genEndNs = epochNanos();

		Thread.sleep(pauseMs);

		this.report(iterations, pauseMs, genStartNs, genEndNs, iterationNs,
			first);
	}

	private void report(final int iterations, final long pauseMs,
			final long genStartNs, final long genEndNs, final long[] iterationNs,
			final String code) throws IOException, NoSuchAlgorithmException {

		final StringBuilder sb = new StringBuilder();
		sb.append("variant=").append(this.variant()).append('\n');
		sb.append("pid=").append(ProcessHandle.current().pid()).append('\n');
		sb.append("java.version=").append(System.getProperty("java.version")).append('\n');
		sb.append("iterations=").append(iterations).append('\n');
		sb.append("pause_ms=").append(pauseMs).append('\n');
		sb.append("top_level_entities=").append(codeLevelModel.getNumberOfTopLevelEntities()).append('\n');
		sb.append("model_start_epoch_ns=").append(modelStartNs).append('\n');
		sb.append("model_end_epoch_ns=").append(modelEndNs).append('\n');
		sb.append("gen_start_epoch_ns=").append(genStartNs).append('\n');
		sb.append("gen_end_epoch_ns=").append(genEndNs).append('\n');
		sb.append("gen_duration_ms=").append((genEndNs - genStartNs) / 1e6).append('\n');
		sb.append("output_length=").append(code.length()).append('\n');
		sb.append("output_sha256=").append(sha256(code)).append('\n');
		sb.append("iteration_ns=");
		for (int i = 0; i < iterationNs.length; i++) {
			if (i > 0) sb.append(',');
			sb.append(iterationNs[i]);
		}
		sb.append('\n');
		sb.append("blackhole=").append(blackhole).append('\n');

		System.out.print(sb);
		final String out = System.getProperty("d3.out");
		if (out != null) {
			final Path p = Paths.get(out);
			if (p.getParent() != null) Files.createDirectories(p.getParent());
			try (PrintWriter w = new PrintWriter(
					Files.newBufferedWriter(p, StandardCharsets.UTF_8))) {
				w.print(sb);
			}
		}
	}

	private static long epochNanos() {
		final Instant now = Instant.now();
		return now.getEpochSecond() * 1_000_000_000L + now.getNano();
	}

	private static String sha256(final String s) throws NoSuchAlgorithmException {
		return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
			.digest(s.getBytes(StandardCharsets.UTF_8)));
	}
}
