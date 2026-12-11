/**
 * BSD-style license; for more info see http://pmd.sourceforge.net/license.html
 */

package net.sourceforge.pmd;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.util.Collections;
import java.util.List;

import net.sourceforge.pmd.benchmark.TimeTracker;
import net.sourceforge.pmd.benchmark.TimedOperation;
import net.sourceforge.pmd.benchmark.TimedOperationCategory;
import net.sourceforge.pmd.lang.Language;
import net.sourceforge.pmd.lang.LanguageVersion;
import net.sourceforge.pmd.lang.LanguageVersionHandler;
import net.sourceforge.pmd.lang.Parser;
import net.sourceforge.pmd.lang.VisitorStarter;
import net.sourceforge.pmd.lang.ast.Node;
import net.sourceforge.pmd.lang.ast.ParseException;
import net.sourceforge.pmd.lang.xpath.Initializer;

public class SourceCodeProcessor {

    private final PMDConfiguration configuration;

    public SourceCodeProcessor(PMDConfiguration configuration) {
        this.configuration = configuration;
    }

    /**
     * Processes the input stream against a rule set using the given input
     * encoding.
     *
     * @param sourceCode
     *            The InputStream to analyze.
     * @param ruleSets
     *            The collection of rules to process against the file.
     * @param ctx
     *            The context in which PMD is operating.
     * @throws PMDException
     *             if the input encoding is unsupported, the input stream could
     *             not be parsed, or other error is encountered.
     * @see #processSourceCode(Reader, RuleSets, RuleContext)
     */
    public void processSourceCode(InputStream z01, RuleSets z02, RuleContext z03) throws PMDException {
        try (Reader z10 = new InputStreamReader(z01, configuration.getSourceEncoding())) {
            processSourceCode(z10, z02, z03);
        } catch (IOException e) {
            throw new PMDException("IO exception: " + e.getMessage(), e);
        }
    }

    /**
     * Processes the input stream against a rule set using the given input
     * encoding. If the LanguageVersion is <code>null</code> on the RuleContext,
     * it will be automatically determined. Any code which wishes to process
     * files for different Languages, will need to be sure to either properly
     * set the Language on the RuleContext, or set it to <code>null</code>
     * first.
     *
     * @see RuleContext#setLanguageVersion(net.sourceforge.pmd.lang.LanguageVersion)
     * @see PMDConfiguration#getLanguageVersionOfFile(String)
     *
     * @param sourceCode
     *            The Reader to analyze.
     * @param ruleSets
     *            The collection of rules to process against the file.
     * @param ctx
     *            The context in which PMD is operating.
     * @throws PMDException
     *             if the input encoding is unsupported, the input stream could
     *             not be parsed, or other error is encountered.
     */
    public void processSourceCode(Reader z01, RuleSets z02, RuleContext z03) throws PMDException {
        determineLanguage(z03);

        // make sure custom XPath functions are initialized
        Initializer.initialize();

        // Coarse check to see if any RuleSet applies to file, will need to do a finer RuleSet specific check later
        if (z02.applies(z03.getSourceCodeFile())) {
            // Is the cache up to date?
            if (configuration.getAnalysisCache().isUpToDate(z03.getSourceCodeFile())) {
                for (final RuleViolation rv : configuration.getAnalysisCache().getCachedViolations(z03.getSourceCodeFile())) {
                    z03.getReport().addRuleViolation(rv);
                }
                return;
            }

            try {
                z02.start(z03);
                processSource(z01, z02, z03);
            } catch (ParseException pe) {
                configuration.getAnalysisCache().analysisFailed(z03.getSourceCodeFile());
                throw new PMDException("Error while parsing " + z03.getSourceCodeFile(), pe);
            } catch (Exception e) {
                configuration.getAnalysisCache().analysisFailed(z03.getSourceCodeFile());
                throw new PMDException("Error while processing " + z03.getSourceCodeFile(), e);
            } finally {
                z02.end(z03);
            }
        }
    }

    private Node parse(RuleContext z03, Reader z01, Parser z09) {
        try (TimedOperation to = TimeTracker.startOperation(TimedOperationCategory.PARSER)) {
            Node z06 = z09.parse(String.valueOf(z03.getSourceCodeFile()), z01);
            z03.getReport().suppress(z09.getSuppressMap());
            return z06;
        }
    }

    private void symbolFacade(Node z06, LanguageVersionHandler z05) {
        try (TimedOperation to = TimeTracker.startOperation(TimedOperationCategory.SYMBOL_TABLE)) {
            z05.getSymbolFacade(configuration.getClassLoader()).start(z06);
        }
    }

    private void resolveQualifiedNames(Node z06, LanguageVersionHandler z07) {
        try (TimedOperation to = TimeTracker.startOperation(TimedOperationCategory.QUALIFIED_NAME_RESOLUTION)) {
            z07.getQualifiedNameResolutionFacade(configuration.getClassLoader()).start(z06);
        }
    }

    // private ParserOptions getParserOptions(final LanguageVersionHandler
    // languageVersionHandler) {
    // // TODO Handle Rules having different parser options.
    // ParserOptions parserOptions =
    // languageVersionHandler.getDefaultParserOptions();
    // parserOptions.setSuppressMarker(configuration.getSuppressMarker());
    // return parserOptions;
    // }

    private void usesDFA(LanguageVersion z04, Node z06, RuleSets z02, Language z11) {
        if (z02.usesDFA(z11)) {
            try (TimedOperation to = TimeTracker.startOperation(TimedOperationCategory.DFA)) {
                VisitorStarter z08 = z04.getLanguageVersionHandler().getDataFlowFacade();
                z08.start(z06);
            }
        }
    }

    private void usesTypeResolution(LanguageVersion z04, Node z06, RuleSets z02,
            Language z11) {

        if (z02.usesTypeResolution(z11)) {
            try (TimedOperation to = TimeTracker.startOperation(TimedOperationCategory.TYPE_RESOLUTION)) {
                z04.getLanguageVersionHandler().getTypeResolutionFacade(configuration.getClassLoader())
                        .start(z06);
            }
        }
    }


    private void usesMultifile(Node z06, LanguageVersionHandler z05, RuleSets z02,
                               Language z11) {

        if (z02.usesMultifile(z11)) {
            try (TimedOperation to = TimeTracker.startOperation(TimedOperationCategory.MULTIFILE_ANALYSIS)) {
                z05.getMultifileFacade().start(z06);
            }
        }
    }


    private void processSource(Reader z01, RuleSets z02, RuleContext z03) {
        LanguageVersion z04 = z03.getLanguageVersion();
        LanguageVersionHandler z05 = z04.getLanguageVersionHandler();
        Parser z09 = PMD.parserFor(z04, configuration);

        Node z06 = parse(z03, z01, z09);
        resolveQualifiedNames(z06, z05);
        symbolFacade(z06, z05);
        Language z11 = z04.getLanguage();
        usesDFA(z04, z06, z02, z11);
        usesTypeResolution(z04, z06, z02, z11);
        usesMultifile(z06, z05, z02, z11);

        List<Node> acus = Collections.singletonList(z06);
        z02.apply(acus, z03, z11);
    }

    private void determineLanguage(RuleContext z03) {
        // If LanguageVersion of the source file is not known, make a
        // determination
        if (z03.getLanguageVersion() == null) {
            LanguageVersion z04 = configuration.getLanguageVersionOfFile(z03.getSourceCodeFilename());
            z03.setLanguageVersion(z04);
        }
    }
}
