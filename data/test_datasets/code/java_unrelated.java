import java.util.ArrayList;
import java.util.List;

public class Inventory {
    private final List<String> items = new ArrayList<>();

    public void add(String item) {
        items.add(item.trim());
    }

    public List<String> search(String prefix) {
        List<String> found = new ArrayList<>();
        for (String item : items) {
            if (item.startsWith(prefix)) {
                found.add(item);
            }
        }
        return found;
    }
}
