package demo.carddemo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.servpp.service.jdbc.DriverManagerJdbcDataSource;
import com.servpp.service.runtime.LocalGeneratedServiceRuntime;
import com.servpp.service.runtime.GeneratedApplicationDeployment;
import demo.carddemo.carddemo.model.AddSecurityUserRequest;
import demo.carddemo.carddemo.model.AuthorizeCardRequest;
import demo.carddemo.carddemo.model.ValidateSummaryAccountRequest;
import demo.carddemo.carddemo.model.SelectSummaryRowRequest;
import demo.carddemo.carddemo.model.MoveSummaryPageRequest;
import demo.carddemo.carddemo.model.ChooseFraudActionRequest;
import demo.carddemo.carddemo.model.SettleFraudActionRequest;
import demo.carddemo.carddemo.model.ExplainDeclineReasonRequest;
import demo.carddemo.carddemo.model.AssessBillPaymentRequest;
import demo.carddemo.carddemo.model.AssessTransactionAddRequest;
import demo.carddemo.carddemo.model.BrowseCardTransactionsRequest;
import demo.carddemo.carddemo.model.BrowseTransactionTypesRequest;
import demo.carddemo.carddemo.model.MaintainTransactionTypeRequest;
import demo.carddemo.carddemo.model.BrowseSecurityUsersRequest;
import demo.carddemo.carddemo.model.CalculateCategoryInterestRequest;
import demo.carddemo.carddemo.model.CompleteInterestGroupRequest;
import demo.carddemo.carddemo.model.CompleteReportSubmissionRequest;
import demo.carddemo.carddemo.model.CompleteCardListRequest;
import demo.carddemo.carddemo.model.CompileDailyReportRowRequest;
import demo.carddemo.carddemo.model.CompileStatementStepRequest;
import demo.carddemo.carddemo.model.DeleteSecurityUserRequest;
import demo.carddemo.carddemo.model.DispatchStatementFileRequest;
import demo.carddemo.carddemo.model.ExtractAccountRequest;
import demo.carddemo.carddemo.model.ListIndexedRecordRequest;
import demo.carddemo.carddemo.model.InquireCardAccountRequest;
import demo.carddemo.carddemo.model.InquireSystemClockRequest;
import demo.carddemo.carddemo.model.ValidateDateRequest;
import demo.carddemo.carddemo.model.ScheduleWaitRequest;
import demo.carddemo.carddemo.model.ApplyTypeChangeRequest;
import demo.carddemo.carddemo.model.PlanSummaryUnloadRequest;
import demo.carddemo.carddemo.model.LoadSegmentRequest;
import demo.carddemo.carddemo.model.OpenPurgeSummaryRequest;
import demo.carddemo.carddemo.model.PurgeAuthorizationDetailRequest;
import demo.carddemo.carddemo.model.ClosePurgeSummaryRequest;
import demo.carddemo.carddemo.model.TakePurgeCheckpointRequest;
import demo.carddemo.carddemo.model.PostCardTransactionRequest;
import demo.carddemo.carddemo.model.ProcessExportRowRequest;
import demo.carddemo.carddemo.model.ProcessImportRowRequest;
import demo.carddemo.carddemo.model.PlanCardAccountUpdateRequest;
import demo.carddemo.carddemo.model.PlanCardListRequest;
import demo.carddemo.carddemo.model.PlanReportSubmissionRequest;
import demo.carddemo.carddemo.model.SaveCardAccountUpdateRequest;
import demo.carddemo.carddemo.model.ReportTransactionAddRequest;
import demo.carddemo.carddemo.model.ReportAuthorizationFraudRequest;
import demo.carddemo.carddemo.model.RouteTransactionAddRequest;
import demo.carddemo.carddemo.model.SettleBillPaymentRequest;
import demo.carddemo.carddemo.model.SignOnRequest;
import demo.carddemo.carddemo.model.ValidateAdminMenuOptionRequest;
import demo.carddemo.carddemo.model.ValidateStandardMenuOptionRequest;
import demo.carddemo.carddemo.model.VerifyDailyTransactionRequest;
import demo.carddemo.carddemo.model.ViewCardAccountRequest;
import demo.carddemo.carddemo.model.UpdateCardRequest;
import demo.carddemo.carddemo.model.UpdateSecurityUserRequest;
import demo.carddemo.carddemo.model.ViewCardDetailRequest;
import demo.carddemo.carddemo.model.ViewCardTransactionRequest;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public final class ScenarioRunner {
    private ScenarioRunner() {}

    public static void main(String[] args) throws Exception {
        var mapper = new ObjectMapper();
        var datasource = new DriverManagerJdbcDataSource(
                "org.h2.Driver", "jdbc:h2:mem:carddemo;DB_CLOSE_DELAY=-1", null, null);
        var runtime = LocalGeneratedServiceRuntime.jsonSnapshots(datasource, mapper, ignored -> null);
        GeneratedApplicationDeployment.install(runtime, "cardDemo");

        try (var input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8))) {
            for (String line; (line = input.readLine()) != null; ) {
                JsonNode envelope = mapper.readTree(line);
                String scenario = envelope.required("scenario").asText();
                JsonNode facts = envelope.required("request");
                boolean seedJournal = envelope.has("journalFixture");
                if (seedJournal) {
                    TransactionViewFixture.seed(datasource, envelope.required("journalFixture"));
                }
                boolean seedMasters = envelope.has("accountUpdateFixture");
                if (seedMasters) {
                    AccountUpdateFixture.seed(datasource, envelope.required("accountUpdateFixture"));
                }
                boolean seedCards = envelope.has("cardMasterFixture");
                if (seedCards) {
                    CardMasterFixture.seed(datasource, envelope.required("cardMasterFixture"));
                }
                boolean seedUsers = envelope.has("userSecurityFixture");
                if (seedUsers) {
                    UserSecurityFixture.seed(datasource, envelope.required("userSecurityFixture"));
                }
                boolean transactionTypes = scenario.equals("browseTransactionTypes")
                        || scenario.equals("maintainTransactionType") || scenario.equals("applyTypeChange");
                if (envelope.has("transactionTypeFixture")) {
                    TransactionTypeFixture.seed(datasource, envelope.required("transactionTypeFixture"));
                }
                if (envelope.has("authorizationFraudFixture")) {
                    AuthorizationFraudFixture.seed(datasource, envelope.required("authorizationFraudFixture"));
                }
                Object request = switch (scenario) {
                    case "validateSummaryAccount" -> mapper.treeToValue(facts, ValidateSummaryAccountRequest.class);
                    case "selectSummaryRow" -> mapper.treeToValue(facts, SelectSummaryRowRequest.class);
                    case "moveSummaryPage" -> mapper.treeToValue(facts, MoveSummaryPageRequest.class);
                    case "chooseFraudAction" -> mapper.treeToValue(facts, ChooseFraudActionRequest.class);
                    case "settleFraudAction" -> mapper.treeToValue(facts, SettleFraudActionRequest.class);
                    case "explainDeclineReason" -> mapper.treeToValue(facts, ExplainDeclineReasonRequest.class);
                    case "authorizeCard" -> mapper.treeToValue(facts, AuthorizeCardRequest.class);
                    case "postCardTransaction" -> mapper.treeToValue(facts, PostCardTransactionRequest.class);
                    case "calculateCategoryInterest" -> mapper.treeToValue(facts, CalculateCategoryInterestRequest.class);
                    case "completeInterestGroup" -> mapper.treeToValue(facts, CompleteInterestGroupRequest.class);
                    case "extractAccount" -> mapper.treeToValue(facts, ExtractAccountRequest.class);
                    case "listIndexedRecord" -> mapper.treeToValue(facts, ListIndexedRecordRequest.class);
                    case "verifyDailyTransaction" -> mapper.treeToValue(facts, VerifyDailyTransactionRequest.class);
                    case "compileDailyReportRow" -> mapper.treeToValue(facts, CompileDailyReportRowRequest.class);
                    case "compileStatementStep" -> mapper.treeToValue(facts, CompileStatementStepRequest.class);
                    case "dispatchStatementFile" -> mapper.treeToValue(facts, DispatchStatementFileRequest.class);
                    case "processExportRow" -> mapper.treeToValue(facts, ProcessExportRowRequest.class);
                    case "processImportRow" -> mapper.treeToValue(facts, ProcessImportRowRequest.class);
                    case "assessBillPayment" -> mapper.treeToValue(facts, AssessBillPaymentRequest.class);
                    case "updateSecurityUser" -> mapper.treeToValue(facts, UpdateSecurityUserRequest.class);
                    case "deleteSecurityUser" -> mapper.treeToValue(facts, DeleteSecurityUserRequest.class);
                    case "addSecurityUser" -> mapper.treeToValue(facts, AddSecurityUserRequest.class);
                    case "browseSecurityUsers" -> mapper.treeToValue(facts, BrowseSecurityUsersRequest.class);
                    case "signOn" -> mapper.treeToValue(facts, SignOnRequest.class);
                    case "validateAdminMenuOption" -> mapper.treeToValue(facts, ValidateAdminMenuOptionRequest.class);
                    case "validateStandardMenuOption" -> mapper.treeToValue(facts, ValidateStandardMenuOptionRequest.class);
                    case "settleBillPayment" -> mapper.treeToValue(facts, SettleBillPaymentRequest.class);
                    case "assessTransactionAdd" -> mapper.treeToValue(facts, AssessTransactionAddRequest.class);
                    case "reportAuthorizationFraud" -> mapper.treeToValue(facts, ReportAuthorizationFraudRequest.class);
                    case "reportTransactionAdd" -> mapper.treeToValue(facts, ReportTransactionAddRequest.class);
                    case "routeTransactionAdd" -> mapper.treeToValue(facts, RouteTransactionAddRequest.class);
                    case "browseTransactionTypes" -> mapper.treeToValue(facts, BrowseTransactionTypesRequest.class);
                    case "maintainTransactionType" -> mapper.treeToValue(facts, MaintainTransactionTypeRequest.class);
                    case "browseCardTransactions" -> mapper.treeToValue(facts, BrowseCardTransactionsRequest.class);
                    case "viewCardTransaction" -> mapper.treeToValue(facts, ViewCardTransactionRequest.class);
                    case "planReportSubmission" -> mapper.treeToValue(facts, PlanReportSubmissionRequest.class);
                    case "completeReportSubmission" -> mapper.treeToValue(facts, CompleteReportSubmissionRequest.class);
                    case "planCardList" -> mapper.treeToValue(facts, PlanCardListRequest.class);
                    case "completeCardList" -> mapper.treeToValue(facts, CompleteCardListRequest.class);
                    case "updateCard" -> mapper.treeToValue(facts, UpdateCardRequest.class);
                    case "viewCardDetail" -> mapper.treeToValue(facts, ViewCardDetailRequest.class);
                    case "applyTypeChange" -> mapper.treeToValue(facts, ApplyTypeChangeRequest.class);
                    case "planSummaryUnload" -> mapper.treeToValue(facts, PlanSummaryUnloadRequest.class);
                    case "loadSegment" -> mapper.treeToValue(facts, LoadSegmentRequest.class);
                    case "openPurgeSummary" -> mapper.treeToValue(facts, OpenPurgeSummaryRequest.class);
                    case "purgeAuthorizationDetail" -> mapper.treeToValue(facts, PurgeAuthorizationDetailRequest.class);
                    case "closePurgeSummary" -> mapper.treeToValue(facts, ClosePurgeSummaryRequest.class);
                    case "takePurgeCheckpoint" -> mapper.treeToValue(facts, TakePurgeCheckpointRequest.class);
                    case "scheduleWait" -> mapper.treeToValue(facts, ScheduleWaitRequest.class);
                    case "validateDate" -> mapper.treeToValue(facts, ValidateDateRequest.class);
                    case "inquireSystemClock" -> mapper.treeToValue(facts, InquireSystemClockRequest.class);
                    case "inquireCardAccount" -> mapper.treeToValue(facts, InquireCardAccountRequest.class);
                    case "viewCardAccount" -> mapper.treeToValue(facts, ViewCardAccountRequest.class);
                    case "planCardAccountUpdate" -> mapper.treeToValue(facts, PlanCardAccountUpdateRequest.class);
                    case "saveCardAccountUpdate" -> mapper.treeToValue(facts, SaveCardAccountUpdateRequest.class);
                    default -> throw new IllegalArgumentException("Unknown scenario " + scenario);
                };
                runtime.executeGeneratedService("carddemo." + scenario, request);
                ObjectNode response = mapper.valueToTree(request);
                if (scenario.equals("signOn")) {
                    response.retain("signOnResult");
                }
                if (seedUsers) {
                    response.set("userSecurityFixture", UserSecurityFixture.read(datasource, mapper));
                }
                if (seedJournal) {
                    response.set("journalFixture", TransactionViewFixture.read(datasource, mapper));
                }
                if (seedMasters) {
                    response.set("accountUpdateFixture", AccountUpdateFixture.read(datasource, mapper));
                }
                if (seedCards) {
                    response.set("cardMasterFixture", CardMasterFixture.read(datasource, mapper));
                }
                if (transactionTypes) {
                    response.set("transactionTypeFixture", TransactionTypeFixture.read(datasource, mapper));
                }
                if (scenario.equals("reportAuthorizationFraud")) {
                    response.set("authorizationFraudFixture", AuthorizationFraudFixture.read(datasource, mapper));
                }
                System.out.println("@RESULT " + mapper.writeValueAsString(response));
            }
        }
    }
}
