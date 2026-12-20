
public class FallthroughTest {
    public static void main(String[] args) {
        int number = 1;

        switch (number) {
            case 1:
                System.out.println("Case 1");

            case 2:
                System.out.println("Case 2");
                break;

            default:
                System.out.println("Default");
        }
    }
}
