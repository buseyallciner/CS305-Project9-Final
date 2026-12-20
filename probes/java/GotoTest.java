
public class GotoTest {
    public static void main(String[] args) {
        System.out.println("Start");

        goto finish;

        System.out.println("Skipped");

        finish:
        System.out.println("End");
    }
}
