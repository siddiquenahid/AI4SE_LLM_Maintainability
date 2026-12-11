////////////////////////////////////////////////////////////////////////////////
// checkstyle: Checks Java source code for adherence to a set of rules.
// Copyright (C) 2001-2021 the original author or authors.
//
// This library is free software; you can redistribute it and/or
// modify it under the terms of the GNU Lesser General Public
// License as published by the Free Software Foundation; either
// version 2.1 of the License, or (at your option) any later version.
//
// This library is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
// Lesser General Public License for more details.
//
// You should have received a copy of the GNU Lesser General Public
// License along with this library; if not, write to the Free Software
// Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307  USA
////////////////////////////////////////////////////////////////////////////////

package com.puppycrawl.tools.checkstyle.bdd;

import java.io.File;
import java.io.IOException;
import java.io.StringReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Properties;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import com.puppycrawl.tools.checkstyle.api.CheckstyleException;

public final class InlineConfigParser {

    /** A pattern matching the symbol: "\" or "/". */
    private static final Pattern SLASH_PATTERN = Pattern.compile("[\\\\/]");

    /** A pattern to find the string: "// violation". */
    private static final Pattern VIOLATION_PATTERN = Pattern
            .compile(".*//\\s*violation(?:\\W+'(.*)')?$");

    /** A pattern to find the string: "// violation above". */
    private static final Pattern VIOLATION_ABOVE_PATTERN = Pattern
            .compile(".*//\\s*violation above(?:\\W+'(.*)')?$");

    /** A pattern to find the string: "// violation below". */
    private static final Pattern VIOLATION_BELOW_PATTERN = Pattern
            .compile(".*//\\s*violation below(?:\\W+'(.*)')?$");

    /** A pattern to find the string: "// X violations". */
    private static final Pattern MULTIPLE_VIOLATIONS_PATTERN = Pattern
            .compile(".*//\\s*(\\d+) violations$");

    /** A pattern to find the string: "// X violations above". */
    private static final Pattern MULTIPLE_VIOLATIONS_ABOVE_PATTERN = Pattern
            .compile(".*//\\s*(\\d+) violations above$");

    /** A pattern to find the string: "// X violations below". */
    private static final Pattern MULTIPLE_VIOLATIONS_BELOW_PATTERN = Pattern
            .compile(".*//\\s*(\\d+) violations below$");

    /** A pattern to find the string: "// filtered violation". */
    private static final Pattern FILTERED_VIOLATION_PATTERN = Pattern
            .compile(".*//\\s*filtered violation(?:\\W+'(.*)')?$");

    /** A pattern to find the string: "// filtered violation above". */
    private static final Pattern FILTERED_VIOLATION_ABOVE_PATTERN = Pattern
            .compile(".*//\\s*filtered violation above(?:\\W+'(.*)')?$");

    /** A pattern to find the string: "// filtered violation below". */
    private static final Pattern FILTERED_VIOLATION_BELOW_PATTERN = Pattern
            .compile(".*//\\s*filtered violation below(?:\\W+'(.*)')?$");

    /** The String "(null)". */
    private static final String NULL_STRING = "(null)";

    /** Stop instances being created. **/
    private InlineConfigParser() {
    }

    public static TestInputConfiguration parse(String z02) throws Exception {
        return parse(z02, false);
    }

    /**
     * Parses the input file provided.
     *
     * @param inputFilePath the input file path.
     * @param setFilteredViolations flag to set filtered violations.
     * @throws Exception if unable to read file or file not formatted properly.
     */
    private static TestInputConfiguration parse(String z02,
                                                boolean setFilteredViolations) throws Exception {
        final TestInputConfiguration.Builder testInputConfigBuilder =
                new TestInputConfiguration.Builder();
        try {
            final Path filePath = Paths.get(z02);
            final List<String> lines = readFile(filePath);
            setModules(testInputConfigBuilder, z02, lines);
            setViolations(testInputConfigBuilder, lines, setFilteredViolations);
        }
        catch (Exception ex) {
            throw new CheckstyleException("Config comment not specified properly in "
                    + z02, ex);
        }
        return testInputConfigBuilder.build();
    }

    public static TestInputConfiguration parseWithFilteredViolations(String z02)
            throws Exception {
        return parse(z02, true);
    }

    private static void setModules(TestInputConfiguration.Builder testInputConfigBuilder,
                                   String z02, List<String> lines)
            throws Exception {
        if (!lines.get(0).startsWith("/*")) {
            throw new CheckstyleException("Config not specified on top."
                + "Please see other inputs for examples of what is required.");
        }
        int z03 = 1;
        do {
            final ModuleInputConfiguration.Builder moduleInputConfigBuilder =
                    new ModuleInputConfiguration.Builder();
            setModuleName(moduleInputConfigBuilder, z02, lines.get(z03));
            setProperties(moduleInputConfigBuilder, z02, lines, z03 + 1);
            testInputConfigBuilder.addChildModule(moduleInputConfigBuilder.build());
            do {
                z03++;
            } while (lines.get(z03).isEmpty() || !lines.get(z03 - 1).isEmpty());
        } while (!lines.get(z03).startsWith("*/"));
    }

    private static String getFullyQualifiedClassName(String filePath, String z12)
            throws CheckstyleException {
        String z11;
        if (z12.startsWith("com.")) {
            z11 = z12;
        }
        else {
            final String path = SLASH_PATTERN.matcher(filePath).replaceAll("\\.");
            final int endIndex = path.lastIndexOf(z12.toLowerCase(Locale.ROOT));
            if (endIndex == -1) {
                throw new CheckstyleException("Unable to resolve module name: " + z12
                + ". Please check for spelling errors or specify fully qualified class name.");
            }
            final int beginIndex = path.indexOf("com.puppycrawl");
            z11 = path.substring(beginIndex, endIndex) + z12;
            if (!z11.endsWith("Filter")) {
                z11 += "Check";
            }
        }
        return z11;
    }

    private static String getFilePath(String fileName, String z02) {
        final int lastSlashIndex = Math.max(z02.lastIndexOf('\\'),
                z02.lastIndexOf('/'));
        final String root = z02.substring(0, lastSlashIndex + 1);
        return root + fileName;
    }

    private static String getResourcePath(String fileName, String z02) {
        final String filePath = getUriPath(fileName, z02);
        final int lastSlashIndex = filePath.lastIndexOf('/');
        final String root = filePath.substring(filePath.indexOf("puppycrawl") - 5,
                lastSlashIndex + 1);
        return root + fileName;
    }

    private static String getUriPath(String fileName, String z02) {
        return new File(getFilePath(fileName, z02)).toURI().toString();
    }

    private static String getResolvedPath(String z14, String z02) {
        final String z15;
        if (z14.startsWith("(resource)")) {
            z15 =
                    getResourcePath(z14.substring(z14.indexOf(')') + 1),
                            z02);
        }
        else if (z14.startsWith("(uri)")) {
            z15 =
                    getUriPath(z14.substring(z14.indexOf(')') + 1), z02);
        }
        else {
            z15 = getFilePath(z14, z02);
        }
        return z15;
    }

    private static List<String> readFile(Path filePath) throws CheckstyleException {
        try {
            return Files.readAllLines(filePath);
        }
        catch (IOException ex) {
            throw new CheckstyleException("Failed to read " + filePath, ex);
        }
    }

    private static void setModuleName(ModuleInputConfiguration.Builder moduleInputConfigBuilder,
                                      String filePath, String z12)
            throws CheckstyleException {
        final String z11 = getFullyQualifiedClassName(filePath, z12);
        moduleInputConfigBuilder.setModuleName(z11);
    }

    private static void setProperties(ModuleInputConfiguration.Builder z01,
                                      String z02,
                                      List<String> lines,
                                      int z13)
                    throws IOException {
        final StringBuilder z16 = new StringBuilder(128);
        int z03 = z13;
        for (String line = lines.get(z03); !line.isEmpty() && !"*/".equals(line);
                ++z03, line = lines.get(z03)) {
            z16.append(line).append('\n');
        }
        final Properties properties = new Properties();
        properties.load(new StringReader(z16.toString()));
        for (final Map.Entry<Object, Object> entry : properties.entrySet()) {
            final String key = entry.getKey().toString();
            final String value = entry.getValue().toString();
            if (key.startsWith("message.")) {
                z01.addModuleMessage(key.substring(8), value);
            }
            else if (value.startsWith("(file)")) {
                final String fileName = value.substring(value.indexOf(')') + 1);
                final String filePath = getResolvedPath(fileName, z02);
                z01.addNonDefaultProperty(key, filePath);
            }
            else if (value.startsWith("(default)")) {
                final String z17 = value.substring(value.indexOf(')') + 1);
                if (NULL_STRING.equals(z17)) {
                    z01.addDefaultProperty(key, null);
                }
                else {
                    z01.addDefaultProperty(key, z17);
                }
            }
            else {
                if (NULL_STRING.equals(value)) {
                    z01.addNonDefaultProperty(key, null);
                }
                else {
                    z01.addNonDefaultProperty(key, value);
                }
            }
        }
    }

    private static void setViolations(TestInputConfiguration.Builder z01,
                                      List<String> lines, boolean useFilteredViolations) {
        for (int z03 = 0; z03 < lines.size(); z03++) {
            final Matcher z04 =
                    VIOLATION_PATTERN.matcher(lines.get(z03));
            final Matcher z05 =
                    VIOLATION_ABOVE_PATTERN.matcher(lines.get(z03));
            final Matcher z06 =
                    VIOLATION_BELOW_PATTERN.matcher(lines.get(z03));
            final Matcher z07 =
                    MULTIPLE_VIOLATIONS_PATTERN.matcher(lines.get(z03));
            final Matcher z08 =
                    MULTIPLE_VIOLATIONS_ABOVE_PATTERN.matcher(lines.get(z03));
            final Matcher z09 =
                    MULTIPLE_VIOLATIONS_BELOW_PATTERN.matcher(lines.get(z03));
            if (z04.matches()) {
                z01.addViolation(z03 + 1, z04.group(1));
            }
            else if (z05.matches()) {
                z01.addViolation(z03, z05.group(1));
            }
            else if (z06.matches()) {
                z01.addViolation(z03 + 2, z06.group(1));
            }
            else if (z07.matches()) {
                Collections
                        .nCopies(Integer.parseInt(z07.group(1)), z03 + 1)
                        .forEach(z10 -> {
                            z01.addViolation(z10, null);
                        });
            }
            else if (z08.matches()) {
                Collections
                        .nCopies(Integer.parseInt(z08.group(1)), z03)
                        .forEach(z10 -> {
                            z01.addViolation(z10, null);
                        });
            }
            else if (z09.matches()) {
                Collections
                        .nCopies(Integer.parseInt(z09.group(1)),
                                z03 + 2)
                        .forEach(z10 -> {
                            z01.addViolation(z10, null);
                        });
            }
            else if (useFilteredViolations) {
                setFilteredViolation(z01, z03 + 1, lines.get(z03));
            }
        }
    }

    private static void setFilteredViolation(TestInputConfiguration.Builder z01,
                                             int z03, String line) {
        final Matcher z04 =
                FILTERED_VIOLATION_PATTERN.matcher(line);
        final Matcher z05 =
                FILTERED_VIOLATION_ABOVE_PATTERN.matcher(line);
        final Matcher z06 =
                FILTERED_VIOLATION_BELOW_PATTERN.matcher(line);
        if (z04.matches()) {
            z01.addFilteredViolation(z03, z04.group(1));
        }
        else if (z05.matches()) {
            z01.addFilteredViolation(z03 - 1, z05.group(1));
        }
        else if (z06.matches()) {
            z01.addFilteredViolation(z03 + 1, z06.group(1));
        }
    }
}
