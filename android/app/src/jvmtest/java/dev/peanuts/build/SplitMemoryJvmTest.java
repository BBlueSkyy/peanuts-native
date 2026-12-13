// PEANUTS: allocation-failure retry plan and bounded split admission.
package dev.peanuts.build;

public final class SplitMemoryJvmTest {
    private static void check(boolean ok) { if (!ok) throw new AssertionError(); }

    public static void main(String[] args) {
        check(BuildMemory.plan(11654, 4613, 0, 4).workers == 4);
        check(BuildMemory.plan(11654, 4613, 1, 4).workers == 2);
        check(BuildMemory.plan(11654, 4613, 2, 4).workers == 1);
        check(BuildMemory.plan(11654, 1400, 0, 4).workers == 1);
        check(BuildMemory.splitPending(4) == 8);
        check(BuildMemory.splitPending(1) == 2);
        check(BuildMemory.splitMemoryFailure("split", "MemoryError: worker allocation failed"));
        check(!BuildMemory.splitMemoryFailure("shaders", "MemoryError"));
        check(!BuildMemory.splitMemoryFailure("split", "invalid package"));
        check(!BuildMemory.splitMemoryFailure("split", null));
        System.out.println("Split memory retry plan passed");
    }
}
