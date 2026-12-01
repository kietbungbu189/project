from src.config import RAW_CSV
from src.extract import read_fact_csv
from src.transform import build_dim_supplier
from src.transform import build_dim_logistics
from src.transform import build_dim_product
from src.transform import attach_keys
from src.config import DB
from src.load import create_db
from src.validate import check_relationship
from src.validate import validate_warehouse
from src.analytics import check_low_stock
from src.analytics import priority_stock
from src.analytics import classify_stock
from src.analytics import total_revenue
from src.analytics import broadcast
from src.analytics import shipping_costs
from src.analytics import boxes_required
from src.log import log_analysis
from src.analytics import below_20_stock
from src.transform import options
from src.analytics import restock
from src.optimize import optimize
from src.config import MATERIAL_AUGUST, MATERIAL_OCTOBER
from src.extract import extract_materials
from src.analytics import check_material_balance
from src.analytics import reorder_basedon_targetstock
from src.config import EIDT_CSV 
import pandas as pd
from src.validate import validate_order
from src.config import OPTIMIZING_TABLE
from src.analytics import analyze_order
from src.config import OPTIMIZING_TABLE2
from src.config import OPTIMIZING_TABLE3
from src.config import UNIFIED_MONTHLY
from src.transform import convert_font
from src.config import FONT_MAPPING

#Which materials are likely to run short, which vendor can cover the gap,...
# and how much cash and extra stock would that order create?

def main():
    print(f"Printing the first 5 rows of {RAW_CSV}")

    raw = read_fact_csv(RAW_CSV)
    suppliers = build_dim_supplier(raw)
    print(f"Raw rows: {len(raw)}")
    print(f"Supplier-location combinations: {len(suppliers)}")
    print(suppliers.head(3))

    logistics = build_dim_logistics(raw)
    print(f"Raw rows: {len(raw)}")
    print(f"Shipping carriers-Transportation modes-Routes combinations: {len(logistics)}")
    print(logistics.head(3))

    products = build_dim_product(raw)
    print(f"Raw rows: {len(raw)}")
    print(f"SKU records: {len(products)}")
    print(products.head(3))

    merge1 = attach_keys(raw, suppliers, ['Supplier name', 'Location'])
    merge2 = attach_keys(merge1, logistics, ['Shipping carriers', 'Transportation modes', 'Routes'])
    merge2 = merge2.drop(columns=['Supplier name', 'Location', 'Shipping carriers', 'Transportation modes', 'Routes', 'Product type', 'Price'])

    unified_monthly_main = extract_materials(MATERIAL_AUGUST, MATERIAL_OCTOBER)
#In your code, unified_monthly_main.iloc[:, 4] already supplies those values. Each value becomes a
    unified_monthly_main.iloc[:,4] = unified_monthly_main.iloc[:,4].apply(lambda a: convert_font(a, FONT_MAPPING))
    unified_monthly_main.to_csv(UNIFIED_MONTHLY, index=False)

    matched_balance_main = check_material_balance(unified_monthly_main)

#keepingg going here

    create_db(products, logistics, suppliers, merge2)
    
    validate_warehouse(DB)

    low_stock = check_low_stock(merge2, 'Stock levels')
    print(low_stock.head(3))

    priority = priority_stock(merge2, 'Stock levels', 'Number of products sold')
    print(priority.head(3))

    classify = merge2['Stock levels'].apply(classify_stock)
    print(classify.head(3))

    total = total_revenue(merge2, 'Revenue generated')
    print(total)

    profit = broadcast(merge2)
    print(profit)

    shipping = shipping_costs(merge2)
    print(shipping.head(3))

    boxes = boxes_required(merge2, 'Number of products sold')
    print(boxes.head(3))

    low_20 = below_20_stock(merge2, 'Stock levels')
    print(low_20.head(3))
    
    log_analysis(merge2, total, low_stock)

    options_to_choose = options(products, suppliers, logistics)
    print(options_to_choose.head(3))

    rstk = restock(low_20, 'Stock levels')
    print(rstk.head(3)) 
    
    added_reord = reorder_basedon_targetstock(merge2)
    print(added_reord.head(3))

    sliced_demand_df = added_reord[['SKU', 'Reorder quantity']]

    sliced_demand_df = sliced_demand_df[sliced_demand_df['Reorder quantity']>0]

    rstk2 = sliced_demand_df.rename(columns={'Reorder quantity': 'Reorder quantity confirmed'})
    review_order = rstk2.rename(columns={'Reorder quantity confirmed': 'Suggested quantity'})
    review_order.insert(loc=2, column='Reorder quantity confirmed', value=rstk2['Reorder quantity confirmed'])
    review_order.to_csv(EIDT_CSV, index=False)
    input("Open order_request.csv ... press Enter to continue")
    review_order2 = pd.read_csv(EIDT_CSV)
    review_order2 = validate_order(review_order2, column='Reorder quantity confirmed', option=1)
    review_order2 = review_order2[review_order2['Reorder quantity confirmed']>0]

    answer_budget = float(input("Please enter budget: "))

    optiz = optimize(options_to_choose, review_order2, budget=answer_budget)
    optiz.to_csv(OPTIMIZING_TABLE, index=False)

    placed_order = validate_order(optiz, column='final order', option=2)
#Because PuLP can split one SKU's order across two different suppliers (for example,...
#... buying 200 from Supplier A and 300 from Supplier B), a single SKU might...
#... appear on multiple rows in purchase_summary
    placed_order = pd.merge(placed_order, review_order2[['SKU', 'Reorder quantity confirmed']], on='SKU', how='left')
    placed_order.to_csv(OPTIMIZING_TABLE2, index=False)
    placed_analyzed_order = analyze_order(placed_order, to_order_column='Reorder quantity confirmed', ordered_column='final order')
    placed_analyzed_order.to_csv(OPTIMIZING_TABLE3, index=False)

if __name__ == "__main__":
    main()

