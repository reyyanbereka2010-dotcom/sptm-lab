// ExportSPTMFunctions.java
//
// Headless Ghidra exporter for the SPTM/DART TOCTOU research lab
// (README section 3).  Written against the Ghidra 12.1.4 headless API
// (analyzeHeadless -postScript), matching the post-scripts used for
// the published analyses.  Exports, for every function:
//   * name, entry point, and the candidate flag (a name or comment
//     hint only -- a symbol-name match is a locator hint, never
//     provenance);
//   * the decompiler output and the disassembly;
//   * the DIRECT call edges recorded in the program database;
//   * non-call references, which are NOT silently treated as calls.
//
// It never patches the program, never writes to the input image, and
// never communicates with a device.
//
// Usage (analyzeHeadless -postScript):
//   ExportSPTMFunctions.java <output-dir> [candidate-regex]
//
// The default candidate regex is:
//   (?i)(dart|gmmu|retype|retyping|drain|bypass|t8110|page.?protect)
//
// Outputs (consumed by lab/diff_ghidra_exports.py):
//   <output-dir>/functions.json   JSON corpus
//   <output-dir>/functions.txt    plain-text corpus for reviewers

import ghidra.app.decompile.DecompInterface;
import ghidra.app.decompile.DecompileOptions;
import ghidra.app.decompile.DecompileResults;
import ghidra.app.decompile.DecompiledFunction;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.symbol.Reference;
import java.io.File;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

public class ExportSPTMFunctions extends GhidraScript {

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 1) {
            throw new IllegalArgumentException(
                "usage: ExportSPTMFunctions.java <output-dir> [candidate-regex]");
        }
        String outDir = args[0];
        String pattern = (args.length > 1) ? args[1]
            : "(?i)(dart|gmmu|retype|retyping|drain|bypass|t8110|page.?protect)";
        Pattern candidatePattern = Pattern.compile(pattern);

        File dir = new File(outDir);
        if (!dir.exists() && !dir.mkdirs()) {
            throw new IllegalStateException("cannot create " + outDir);
        }

        DecompInterface decomp = new DecompInterface();
        decomp.setOptions(new DecompileOptions());
        if (!decomp.openProgram(currentProgram)) {
            throw new IllegalStateException("decompiler failed to open program");
        }

        PrintWriter json = new PrintWriter(new File(dir, "functions.json"));
        PrintWriter corpus = new PrintWriter(new File(dir, "functions.txt"));
        json.println("{");
        json.println("  \"program\": " + quote(currentProgram.getName()) + ",");
        json.println("  \"candidate_pattern\": " + quote(pattern) + ",");
        json.println("  \"functions\": [");

        FunctionIterator it = currentProgram.getFunctionManager()
            .getFunctions(true);
        int count = 0;
        while (it.hasNext()) {
            Function fn = it.next();
            emit(json, corpus, fn, decomp, candidatePattern, count > 0);
            count++;
        }

        json.println("  ]");
        json.println("}");
        corpus.close();
        json.close();
        decomp.dispose();
        println("exported " + count + " functions to " + outDir);
    }

    // One function: a JSON record plus a corpus entry.  Call-type
    // references become "callees"; every other reference -- including
    // references without a resolved destination -- is exported under
    // "non_call_refs" and is never reported as a call.
    private void emit(PrintWriter json, PrintWriter corpus, Function fn,
                      DecompInterface decomp, Pattern pattern,
                      boolean needsComma) {
        String name = fn.getName();
        String comment = fn.getComment() == null ? "" : fn.getComment();
        boolean isCandidate = pattern.matcher(name).find()
            || pattern.matcher(comment).find();

        List<String> callers = new ArrayList<>();
        for (Function c : fn.getCallingFunctions(monitor)) {
            callers.add(c.getName() + "@" + c.getEntryPoint());
        }

        List<String> callees = new ArrayList<>();
        List<String> refs = new ArrayList<>();
        StringBuilder asm = new StringBuilder();
        InstructionIterator ins = currentProgram.getListing()
            .getInstructions(fn.getBody(), true);
        while (ins.hasNext()) {
            Instruction in = ins.next();
            asm.append(in.getAddress()).append("  ")
                .append(in.toString()).append("\n");
            for (Reference r : in.getReferencesFrom()) {
                String to = r.getToAddress() == null
                    ? "(unresolved)"
                    : r.getToAddress().toString();
                if (r.getToAddress() != null
                        && r.getReferenceType().isCall()) {
                    callees.add(to);
                } else {
                    refs.add(to);
                }
            }
        }

        String decompiled = "";
        try {
            DecompileResults results =
                decomp.decompileFunction(fn, 30, monitor);
            if (results != null && results.decompileCompleted()) {
                DecompiledFunction df = results.getDecompiledFunction();
                if (df != null) {
                    decompiled = df.getC();
                }
            }
        } catch (Exception e) {
            decompiled = "";
        }

        if (needsComma) {
            json.println(",");
        }
        json.println("    {");
        json.println("      \"name\": " + quote(name) + ",");
        json.println("      \"entry\": "
            + quote(fn.getEntryPoint().toString()) + ",");
        json.println("      \"is_candidate\": " + isCandidate + ",");
        json.println("      \"callers\": " + quoteList(callers) + ",");
        json.println("      \"callees\": " + quoteList(callees) + ",");
        json.println("      \"non_call_refs\": " + quoteList(refs) + ",");
        json.println("      \"decompiled\": " + quote(decompiled) + ",");
        json.println("      \"disassembly\": " + quote(asm.toString()));
        json.println("    }");

        corpus.println("==== " + name + " ====");
        if (isCandidate) {
            corpus.println("[candidate]");
        }
        corpus.println(decompiled);
        corpus.println();
    }

    // JSON string quoting without depending on a JSON library.
    private static String quote(String s) {
        StringBuilder sb = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            switch (c) {
                case '"': sb.append("\\\"");
                case '\\': sb.append("\\\\");
                case '\n': sb.append("\\n");
                case '\r': sb.append("\\r");
                case '\t': sb.append("\\t");
                default:
                    if (c < 0x20) sb.append(String.format("\\u%04x", (int) c));
                    else sb.append(c);
            }
        }
        return sb.append('"').toString();
    }

    private static String quoteList(List<String> items) {
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < items.size(); i++) {
            if (i > 0) sb.append(", ");
            sb.append(quote(items.get(i)));
        }
        return sb.append(']').toString();
    }
}