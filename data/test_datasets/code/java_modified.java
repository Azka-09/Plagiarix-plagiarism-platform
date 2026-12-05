// Wallet implementation
public class Wallet {
    private double funds;

    public Wallet(double start) { funds = start; }

    public boolean takeOut(double value) {
        if (value <= 0 || value > funds) { return false; }
        funds -= value;
        return true;
    }

    public void putIn(double value) {
        if (value > 0) { funds += value; }
    }

    public double currentFunds() { return funds; }
}
