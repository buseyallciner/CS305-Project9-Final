public class LabelledBreakTest {
    public static void main(String[] args) {
        outer:
        for (int i = 0; i < 2; i++) {
            for (int j = 0; j < 2; j++) {
                System.out.println(i + "," + j);
                if (j == 0) break outer;
            }
            System.out.println("After inner loop");
        }
        System.out.println("Done");
    }
}
